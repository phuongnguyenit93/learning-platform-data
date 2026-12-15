# Parallel Streams, Execution Ordering, and Safe Usage Conditions

A **parallel stream** is a way to ask the Java Stream API to split work over a data source into parts that can be processed concurrently. In Java 27, switching a processing flow from sequential to parallel often takes only calling `parallelStream()` or `parallel()`. However, this small syntactic change can affect **execution order**, **safety of shared state**, **how results are combined**, and **performance**.

This lesson belongs to the **Stream Data Processing** chapter, within the scope of Java 27 and currently applicable practices. The focus is not on "making every stream run in parallel," but on knowing **when parallel streams produce correct results, when they can help, and when sequential processing should be kept**.

## 1. From Sequential Streams to Parallel Streams

A Stream represents a pipeline consisting of a source, intermediate operations, and a terminal operation.

~~~text
Data source
     |
     v
 filter -> map -> sorted    (intermediate operations)
                         |
                         v
                  collect / sum / count
                    (terminal operation)
~~~

Intermediate operations like `filter` and `map` are usually **lazy**: they merely build a processing description without immediately traversing data. The pipeline starts executing when a terminal operation is invoked.

Sequential example:

~~~java
import java.util.List;

public class SequentialExample {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

        long total = numbers.stream()
                .filter(n -> n % 2 == 0)
                .mapToLong(n -> (long) n * n)
                .sum();

        System.out.println(total); // 4 + 16 + 36 = 56
    }
}
~~~

Version requesting parallel execution:

~~~java
long total = numbers.parallelStream()
        .filter(n -> n % 2 == 0)
        .mapToLong(n -> (long) n * n)
        .sum();

System.out.println(total); // 56
~~~

Both pipelines share the **same computational meaning**. For this input, integer-type addition does not overflow, so the expected result is 56. What differs is how the runtime may schedule processing parts of the source.

### 1.1. Three Ways to Enable or Disable Parallel Mode

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4);

boolean a = numbers.stream().isParallel();          // false
boolean b = numbers.parallelStream().isParallel();  // true
boolean c = numbers.stream().parallel().isParallel(); // true

long sum = numbers.parallelStream()
        .sequential()
        .mapToLong(Integer::longValue)
        .sum();

System.out.println(sum); // 10
~~~

- `collection.stream()` normally creates a sequential stream.
- `collection.parallelStream()` normally creates a parallel stream.
- `stream.parallel()` requests switching the pipeline to parallel mode.
- `stream.sequential()` requests sequential mode.
- `isParallel()` reports the stream's mode; it **does not prove work actually ran across multiple threads**.

Within a single pipeline, calls to `parallel()` and `sequential()` affect the execution mode of the entire pipeline; do not assume each stage of a pipeline runs in its own fixed mode.

### 1.2. Parallel Does Not Mean Faster

Switching to `parallelStream()` is a **request for the runtime to attempt parallel exploitation**, not a promise that the program will run faster or spawn a fixed number of threads.

There is overhead for splitting the source, scheduling tasks, exchanging data, and combining results. With small datasets or very lightweight per-element operations, these costs can outweigh the time saved.

## 2. How Parallel Streams Process Data

A parallel stream generally attempts to split the source into smaller chunks to process independently and then combine the results.

~~~text
                Source: [1, 2, 3, 4, 5, 6, 7, 8]
                               |
                       split into chunks
                     /                   \
           [1, 2, 3, 4]             [5, 6, 7, 8]
              /     \                  /     \
            [1,2]  [3,4]           [5,6]   [7,8]
               \     /                 \     /
               combine                 combine
                     \                 /
                        final result
~~~

This diagram is illustrative: the runtime is not obligated to split strictly in half, use exactly four tasks, or run every branch on a separate thread.

### 2.1. Role of Spliterator

Data sources normally provide a `Spliterator` to support traversal and splitting. `Spliterator.trySplit()` attempts to produce a child spliterator responsible for a portion of remaining elements.

Sources convenient to split include arrays, `ArrayList`, and known-size numeric ranges. Sources that are hard to split evenly, unsized, or must be walked sequentially from the beginning to locate elements may yield less benefit.

Characteristics such as `SIZED`, `SUBSIZED`, and `ORDERED` help the Stream API understand the source better. However, looking solely at source characteristics is **insufficient** to conclude a parallel stream will definitely be effective.

### 2.2. Runtime and Execution Threads

In common JDK implementations, parallel streams typically rely on fork/join infrastructure, including execution via the common `ForkJoinPool`. This is an operational detail to observe when measuring performance, not a reason for applications to assume ordering, thread counts, or a specific thread per element.

A parallel pipeline may execute callbacks across multiple worker threads. Therefore:

- Do not assume the thread calling the terminal operation will process all elements.
- Do not assume each element is assigned to a stable thread.
- Do not rely on a specific thread count to guarantee correctness.
- Do not treat parallel stream as an API for selecting a custom executor per pipeline.

If you need precise control over thread pools, scheduling policies, task cancellation, or concurrency limits, consider a more suitable task model instead of defaulting to parallel streams.

## 3. Three Ordering Concepts to Distinguish

A common point of confusion is that **source element order** does not necessarily match **callback execution order**.

### 3.1. Encounter Order

*Encounter order* is the element ordering determined by the source or an operation in the pipeline.

- `List.of("An", "Bình", "Chi")` has encounter order matching list order.
- `ArrayList` has encounter order by index position.
- `TreeSet` has traversal order per its comparator or natural ordering.
- `HashSet` does not guarantee a stable encounter order.
- `sorted()` establishes an ordering for its sorted output.

When a source has encounter order, many Stream operations preserve those ordering semantics whenever required by the operation's contract, even when elements are processed across multiple threads.

### 3.2. Callback Execution Order

When running:

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 8)
        .parallel()
        .forEach(System.out::println);
~~~

Line print order is unpredictable. For instance, one run may print 6 before 1, whereas another run may print 1 before 6.

Printed output depends on task scheduling. There is **no fixed print order** for `forEach` on a parallel stream.

### 3.3. Order in the Terminal Operation Result

A terminal operation such as `toList()` can preserve encounter order:

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = IntStream.rangeClosed(1, 8)
        .parallel()
        .boxed()
        .toList();

System.out.println(values);
// [1, 2, 3, 4, 5, 6, 7, 8]
~~~

Even though work can complete out of order, `toList()` returns a list in encounter order if the stream has encounter order.

**Conclusion:** Having encounter order does not mean callbacks are invoked sequentially, and callbacks executing out of order does not mean the final result must lose order.

## 4. forEach and forEachOrdered

`forEach` is appropriate when per-element actions require no ordering relationship.

~~~java
List<String> names = List.of("An", "Bình", "Chi");

names.parallelStream()
        .forEach(System.out::println);
// Line order is not guaranteed.
~~~

When actions must be observed in encounter order, use `forEachOrdered`:

~~~java
names.parallelStream()
        .forEachOrdered(System.out::println);
// An
// Bình
// Chi
~~~

For streams with encounter order, `forEachOrdered` executes actions in that order. The API also specifies a *happens-before* relationship between the action on one element and the action on the next element. However, **never assume all actions execute on the same thread**.

### 4.1. Why Can forEachOrdered Reduce Parallel Benefits?

To preserve order, the runtime may have to wait for a previous element's result before performing the action for the next element. If significant work lives directly inside `forEachOrdered`, coordination can become a bottleneck.

If the goal is building an ordered output list, usually prefer:

~~~java
List<String> upper = names.parallelStream()
        .map(String::toUpperCase)
        .toList();

System.out.println(upper); // [AN, BÌNH, CHI]
~~~

Instead of creating a mutable list and pushing items into it from `forEachOrdered`. Using `toList()` states result intent clearly and avoids unnecessary side effects.

### 4.2. forEachOrdered Does Not Make the Whole Pipeline Sequential

~~~java
names.parallelStream()
        .map(name -> name.toUpperCase())
        .forEachOrdered(System.out::println);
~~~

`map` can still run in parallel and out of execution order, while the final action of `forEachOrdered` is coordinated in encounter order.

Therefore, do not use `forEachOrdered` as a "fix" for shared-state access bugs inside `map` or `filter`.

## 5. findFirst, findAny, and the Meaning of "First Element"

Two terminal operations often confused:

- `findFirst()` prioritizes the first element in encounter order if the stream is ordered.
- `findAny()` may return any matching element; this gives the runtime greater flexibility during parallel execution.

~~~java
import java.util.List;
import java.util.Optional;

List<String> names = List.of("An", "Bình", "Chi", "Dung");

Optional<String> first = names.parallelStream()
        .filter(name -> name.length() >= 3)
        .findFirst();

System.out.println(first.orElse("None")); // Bình
~~~

With the same data:

~~~java
Optional<String> any = names.parallelStream()
        .filter(name -> name.length() >= 3)
        .findAny();

System.out.println(any.orElse("None"));
// May be Bình, Chi, or Dung.
~~~

If business logic needs "the first record by priority order," `findAny` **cannot replace** `findFirst`.

If you merely need any matching element, `findAny` expresses that intent accurately and often gives the runtime more room to optimize in parallel.

Note: when the source has no encounter order, `findFirst` also cannot infer a stable business "first element."

## 6. ordered, unordered, and sorted

### 6.1. unordered() Drops Ordering Requirements; It Does Not Shuffle Data

`unordered()` marks a pipeline as **not needing to maintain encounter order**. It does not mean randomly shuffling elements.

~~~java
List<Integer> selected = IntStream.rangeClosed(1, 100)
        .parallel()
        .unordered()
        .limit(5)
        .boxed()
        .toList();

System.out.println(selected);
~~~

Once the ordering requirement is dropped, the five chosen elements might not be 1, 2, 3, 4, 5. Do not attach "first five numbers" semantics to this result.

In some cases, dropping the ordering requirement helps `limit`, `distinct`, or related operations run more efficiently in parallel. Only use it when **the problem genuinely does not require ordering**.

### 6.2. sorted() Establishes a Meaningful Order

~~~java
List<Integer> ordered = List.of(9, 2, 7, 1, 5)
        .parallelStream()
        .sorted()
        .toList();

System.out.println(ordered); // [1, 2, 5, 7, 9]
~~~

`sorted()` is a **stateful** operation: it generally must inspect and arrange many elements before emitting results. Even though it can execute in parallel, it is not an element-local independent operation like `map`.

If using `sorted().findFirst()` to get the minimum value, consider `min(...)`: `min` states the goal directly and can avoid the cost of sorting the entire dataset.

### 6.3. Operations Requiring Special Attention to Ordering

| Operation | Meaning When Source Is Ordered | Parallel Considerations |
|---|---|---|
| `map`, `filter` | Semantically preserves encounter order | Callbacks may run out of order |
| `distinct` | Retains the first occurrence among duplicates, if ordered | May require coordination and state |
| `sorted` | Establishes sorted order | Usually requires buffering/coordination |
| `limit(n)` | Selects first n elements in encounter order | Sometimes more expensive in parallel pipelines |
| `skip(n)` | Skips first n elements in encounter order | May require coordination |
| `takeWhile` | Takes contiguous matching prefix on an ordered stream | Prefix guarantees can be costly |
| `dropWhile` | Drops contiguous matching prefix on an ordered stream | Not equivalent to `filter` |
| `findFirst` | Picks first matching element in encounter order | May need to wait for earlier chunks |
| `findAny` | Picks any matching element | Usually more flexible in parallel |

With `takeWhile` or `dropWhile` on an unordered source, the meaning of "prefix" changes per specification; do not use them instead of `filter` if the requirement is processing every matching element.

## 7. The Most Important Rule: Do Not Interfere with the Source

The Stream API requires standard behavioral functions to be **non-interfering**: do not modify the structure or data of the source while the pipeline is consuming it in ways violating the contract.

Broken example with `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers =
        new ArrayList<>(List.of(1, 2, 3, 4, 5));

// UNSAFE example: never use in production logic.
numbers.parallelStream()
        .filter(n -> {
            if (n % 2 == 0) {
                numbers.remove(n);
            }
            return true;
        })
        .count();
~~~

The snippet mutates the source collection inside a callback. Consequences include exceptions, skipped elements, wrong results, or undefined behavior. Not observing `ConcurrentModificationException` in one run **does not prove the code is safe**.

The right way to remove even elements from a mutable collection is as a separate step:

~~~java
numbers.removeIf(n -> n % 2 == 0);
~~~

If you only need a list of odd elements without modifying the source:

~~~java
List<Integer> odd = numbers.stream()
        .filter(n -> n % 2 != 0)
        .toList();
~~~

While a pipeline is active, treat the source data as **unmodified** during the terminal operation's consumption, unless the source and access pattern have an explicit concurrent contract and compatible algorithm.

## 8. Stateless Behavior: Avoiding Shared State in Callbacks

In addition to non-interference, callbacks like `map` and `filter` should be **stateless**: each invocation's result depends only on its input and relevant immutable data, not on state modified by other invocations.

### 8.1. Broken Example: Writing to an ArrayList from Multiple Workers

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> results = new ArrayList<>();

// WRONG example: multiple threads may call ArrayList.add concurrently.
IntStream.range(0, 10_000)
        .parallel()
        .forEach(results::add);
~~~

`ArrayList` is not designed for concurrent modification by multiple threads without proper synchronization. Results can lose elements, have wrong sizes, or fail with exceptions.

The right way is letting the Stream API collect results:

~~~java
List<Integer> results = IntStream.range(0, 10_000)
        .parallel()
        .boxed()
        .toList();

System.out.println(results.size()); // 10000
~~~

`toList()` produces an unmodifiable result list; with an ordered source like `IntStream.range`, the result order remains the range order.

### 8.2. Why synchronizedList Is Often Not the Best Fix

You can wrap `ArrayList` with `Collections.synchronizedList(...)` to guard each insertion. However, `parallelStream().forEach(synchronizedList::add)`:

- Still may fail to preserve encounter order.
- Creates lock contention when multiple workers write together.
- Expresses the problem less clearly than `collect` or `toList`.

A thread-safe container does not automatically turn an algorithm built around order, indices, or multi-step invariants into a correct one.

### 8.3. AtomicInteger Does Not Automatically Fix Logic Bugs

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

List<Integer> observed = List.of(10, 20, 30, 40)
        .parallelStream()
        .map(value -> value + counter.getAndIncrement())
        .toList();
~~~

`AtomicInteger` makes increment operations atomic, yet **does not guarantee which element receives which counter value**. Results can vary depending on callback execution order.

If business logic needs positional indices attached to elements, work over an explicit index range or keep sequential execution:

~~~java
List<String> names = List.of("An", "Bình", "Chi");

List<String> indexed = IntStream.range(0, names.size())
        .mapToObj(i -> i + ": " + names.get(i))
        .toList();

System.out.println(indexed);
// [0: An, 1: Bình, 2: Chi]
~~~

Using indices from an immutable source creates deterministic mapping without sharing an incrementing counter among workers.

## 9. Reduction: Combining Correctly

Parallel streams must combine results from multiple branches. Thus, the combining function in `reduce` must be suitable for splitting and combining across arbitrary groupings.

### 9.1. Associativity

A binary operation is associative when:

\[
(a \circ b) \circ c = a \circ (b \circ c)
\]

For instance, integer addition under an appropriate arithmetic model is associative. Subtraction is not associative:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

If you pass subtraction to `reduce` expecting the sequential result, parallel execution can yield a different answer:

~~~java
// DO NOT USE as a reduction guaranteeing arithmetic results:
// Subtraction is not associative.
int result = List.of(10, 3, 2)
        .parallelStream()
        .reduce(0, (a, b) -> a - b);
~~~

`reduce` is not responsible for preserving the parenthesization expected by an application when the combining function violates the associativity contract.

### 9.2. Identity Must Be a Neutral Element

With `reduce(identity, accumulator)`, identity must leave values unchanged when combined:

~~~java
int sum = List.of(1, 2, 3, 4)
        .parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

`0` is the additive identity. A common mistake is passing a starting value other than the identity:

~~~java
// LOGICALLY WRONG for reduction:
int sum = List.of(1, 2, 3, 4)
        .parallelStream()
        .reduce(10, Integer::sum);
~~~

Each branch may start with the identity, so parallel combination can add 10 multiple times. If you need to add a one-time fixed fee, sum using identity 0 and add the fee afterward:

~~~java
int fee = 10;

int total = List.of(1, 2, 3, 4)
        .parallelStream()
        .reduce(0, Integer::sum)
        + fee;

System.out.println(total); // 20
~~~

### 9.3. Combiner Functions Must Have No Side Effects

~~~java
long total = List.of(10, 20, 30, 40)
        .parallelStream()
        .mapToLong(Integer::longValue)
        .sum();

System.out.println(total); // 100
~~~

This snippet uses an aggregation whose contract fits parallel execution. Avoid letting an accumulator or combiner write into a shared variable or collection not designed for concurrent access.

### 9.4. Three-Argument reduce

The `reduce(identity, accumulator, combiner)` overload is especially important when the result type differs from the source element type:

~~~java
import java.util.List;

long totalLength = List.of("Java", "Stream", "API")
        .parallelStream()
        .reduce(
                0L,
                (subtotal, word) -> subtotal + word.length(),
                Long::sum
        );

System.out.println(totalLength); // 13
~~~

In this example:

- Identity: `0L`.
- Accumulator: adds one word's length to a subtotal.
- Combiner: combines branch subtotals using addition.

`combiner` must be compatible with `accumulator`; together with identity, they must satisfy the `reduce` contract. Never use a single mutable object as identity and mutate it across branches, as that causes corrupted shared state.

For summing lengths, the clearer style is:

~~~java
long totalLength = List.of("Java", "Stream", "API")
        .parallelStream()
        .mapToLong(String::length)
        .sum();
~~~

## 10. Floating-Point Numbers and Result Determinism

Distinguish **mathematically deterministic results** from **actual computed floating-point results**.

For `double` or `float`, addition is not strictly associative due to rounding:

~~~text
(a + b) + c may differ from a + (b + c)
~~~

Because a parallel stream may group additions differently from a sequential stream, floating-point sums can differ in trailing digits.

~~~java
double sum = List.of(1e16, 1.0, -1e16)
        .parallelStream()
        .mapToDouble(Double::doubleValue)
        .sum();
~~~

Do not use exact bitwise equality between a parallel `double` result and a manually ordered sequential summation to prove an algorithm right or wrong. For exact monetary calculations, model money as integer smallest units (cents, dong, etc.) or `BigDecimal` with an explicit rounding policy.

**Note:** even when a combining operation is associative, if results can overflow integer types, check value bounds and choose a suitable type. Parallelism does not solve overflow.

## 11. collect and Safe Result Gathering

`collect` and well-designed collectors combine local results without requiring users to synchronize a shared list or map manually.

### 11.1. toList Preserves Order of Ordered Sources

~~~java
List<String> names = List.of("An", "Bình", "Chi");

List<String> upper = names.parallelStream()
        .map(String::toUpperCase)
        .toList();

System.out.println(upper);
// [AN, BÌNH, CHI]
~~~

`Stream.toList()` returns an unmodifiable list. If a mutable `ArrayList` is needed:

~~~java
import java.util.ArrayList;
import java.util.stream.Collectors;

ArrayList<String> upper = names.parallelStream()
        .map(String::toUpperCase)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

Do not confuse `Stream.toList()` with `Collectors.toList()`: `Collectors.toList()` makes no guarantee on concrete type or mutability of the returned list.

### 11.2. groupingBy: Grouping Elements by Key

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String category, String name) {}

List<Product> products = List.of(
        new Product("Book", "Java"),
        new Product("Tool", "IDE"),
        new Product("Book", "Algorithms")
);

Map<String, List<Product>> byCategory = products.parallelStream()
        .collect(Collectors.groupingBy(Product::category));

System.out.println(byCategory.get("Book"));
// [Product[category=Book, name=Java],
//  Product[category=Book, name=Algorithms]]
~~~

`groupingBy` uses a proper collector mechanism to merge branch results. Do not replace it with manually calling `map.computeIfAbsent(...)` on a shared `HashMap` inside a parallel `forEach`.

Map key iteration order is not guaranteed merely because the input stream is ordered. If you need an explicitly ordered map, choose an appropriate map/comparator.

### 11.3. groupingByConcurrent and Ordering Trade-Offs

~~~java
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Long> counts =
        products.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Product::category,
                        Collectors.counting()
                ));

System.out.println(counts.get("Book")); // 2
~~~

`groupingByConcurrent` returns a **concurrent** and **unordered** collector. It can fit scenarios aggregating by key where **encounter order does not matter**.

However:

- The result is a `ConcurrentMap`, with no guaranteed key order.
- Do not assume element order inside group lists matches source order when the downstream collector builds lists.
- A concurrent collector does not mean element objects or downstream containers are safe for concurrent application mutation after collecting.
- Adding `Concurrent` to the name does not automatically make it faster; benchmark on real data.

### 11.4. toConcurrentMap and Duplicate Keys

~~~java
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record Sale(String region, long amount) {}

List<Sale> sales = List.of(
        new Sale("VN", 100),
        new Sale("US", 200),
        new Sale("VN", 300)
);

ConcurrentMap<String, Long> totals =
        sales.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        Sale::region,
                        Sale::amount,
                        Long::sum
                ));

System.out.println(totals.get("VN")); // 400
~~~

Here two elements share key `VN`, so the merge function `Long::sum` is needed. Using `toMap` or `toConcurrentMap` without a merge function when duplicate keys arise can throw `IllegalStateException`.

Do not infer insertion order into the map from the stream's initial order.

## 12. When Does Using parallelStream Make Sense?

Parallel streams can be beneficial when several conditions hold together:

1. **Input is sufficiently large** so split/coordination overhead does not dominate useful work.
2. **Per-element work is substantial** and can run independently.
3. **Source splits cleanly**, such as arrays, `ArrayList`, or `IntStream.range`.
4. **Callbacks are stateless and non-interfering**, never mutating the source or relying on mutable shared state that affects outcomes.
5. **Aggregation is valid**, with associativity and proper identity/combiner.
6. **No unnecessary execution-order constraints**, or the application accepts the cost of preserving order.
7. **Execution environment has available resources**, and parallelism does not starve critical concurrent tasks.
8. **Performance has been measured** on representative data, JDK, and infrastructure.

### 12.1. Potentially Suitable Example

Independent computation over a large in-memory dataset:

~~~java
import java.util.stream.IntStream;

long count = IntStream.range(0, 1_000_000)
        .parallel()
        .filter(n -> {
            long x = (long) n * n + 7;
            return x % 13 == 0;
        })
        .count();

System.out.println(count);
~~~

This illustrates only a safe pipeline structure, **not a claim that a parallel version of such lightweight work will run faster**. Actual benefit must be measured in real conditions.

### 12.2. Commonly Unsuitable Scenarios

- Data has only dozens of elements and per-element work is trivial.
- Each element calls a non-thread-safe API without proper protection.
- Callbacks modify the source collection or write to shared mutable variables.
- Business logic requires side effects to happen strictly in order, waiting on earlier elements.
- Stream has many stateful operations and requires strict encounter-order preservation.
- Work mainly consists of network waits, database queries, or blocking I/O.
- The application needs per-pipeline concurrency limits against external services or per-task timeouts/cancellations.

Parallel streams typically fit best for **in-memory, CPU-bound, element-independent computation**. For many independent I/O tasks, modern Java offers clearer alternatives such as executors or virtual threads, depending on architecture and coordination needs.

## 13. I/O, the Common Pool, and Resource Contention Risks

A frequent question is:

> Should `parallelStream()` be used to make HTTP API calls or run database queries per element?

For long-blocking operations, caution is needed. Parallel streams do not directly expose an interface to assign a dedicated executor per pipeline or manage external API rate limits per business rules.

If many tasks block while holding worker threads, application throughput can suffer. On common JDKs, sharing fork/join infrastructure across workloads also creates resource-contention risks.

Example to avoid by default when calling external services:

~~~java
// Illustrates an option that may be UNSUITABLE:
// List<Response> responses = ids.parallelStream()
//         .map(id -> httpClient.callBlocking(id))
//         .toList();
~~~

The issue is not that parallel streams are strictly illegal for I/O, but that they **do not solve connection pooling, retries, timeouts, rate limiting, cancellation, or load backpressure**.

If a design needs to run many independent blocking I/O operations, consider a task mechanism with its own executor/concurrency limit. For instance, Java provides virtual threads via `Executors.newVirtualThreadPerTaskExecutor()` for appropriate blocking I/O cases. **Virtual threads do not make CPU-bound code run faster automatically**, nor do they replace rate/load limiting for external services.

## 14. Do Not Infer Performance Solely from CPU Count

One way to evaluate parallel streams is comparing sequential and parallel timings. However, measuring once with `System.currentTimeMillis()` is insufficient for reliable conclusions.

### 14.1. Factors Distorting Measurements

- JVM warm-up and JIT compilation.
- Garbage collection and memory allocation.
- Data size and distribution.
- Actual CPU cores available in the deployment environment.
- CPU contention from other processes/tasks.
- Source splitting and result merging costs.
- Collector characteristics, especially with ordering.
- Memory access speed and cache locality.

For microbenchmarks, use dedicated tools like **JMH** and design benchmarks so the runtime cannot optimize away unused results.

### 14.2. Measuring the Right Target

Compare two pipelines producing **the exact same business result**:

~~~java
long sequential = values.stream()
        .mapToLong(Long::longValue)
        .sum();

long parallel = values.parallelStream()
        .mapToLong(Long::longValue)
        .sum();

if (sequential != parallel) {
    throw new AssertionError("Results differ");
}
~~~

Checking `sequential == parallel` in a simple integer example is a reasonable sanity check when both aggregations share semantics. Still, equality alone is not enough to prove thread safety or correctness of complex operations.

If the benefit is unclear, the sequential version is usually easier to read, trace, test, and predict in cost.

## 15. Designing Deterministic Results Instead of Relying on Thread Scheduling

When business logic requires consistent output, know which aspects must be deterministic:

| Requirement | Appropriate Design |
|---|---|
| Output list must match source order | Ordered source; use `map/filter` and `toList()` |
| Need only an order-independent total | Use associative reduce with valid identity or primitive `sum()` |
| Need first element by priority | Sort/establish encounter order, then `findFirst()` |
| Need just any matching element | Can use `findAny()` |
| Do not care about result set order | Use an appropriate collector; consider `unordered()` |
| Need actions executed in encounter order | `forEachOrdered()`, while understanding its cost |
| Need ordering and complex side effects | Consider sequential stream or another algorithm |
| Need system-wide state invariants | Business-level synchronization or transactions; stream alone is insufficient |

Avoid relying on logs, `Thread.currentThread().getName()` order, or callback invocation order to validate business results.

## 16. Complete Example: Aggregating Revenue and Priority Orders

Example using a `record` to represent orders with immutable fields, valid aggregations, and an ordered `List` source.

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class ParallelSalesDemo {
    record Sale(
            String id,
            String category,
            long amountInDong
    ) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("S-001", "BOOK", 120_000),
                new Sale("S-002", "TECH", 550_000),
                new Sale("S-003", "BOOK", 80_000),
                new Sale("S-004", "TECH", 350_000),
                new Sale("S-005", "FOOD", 60_000)
        );

        // 1. Total order value: independent reduction.
        long total = sales.parallelStream()
                .mapToLong(Sale::amountInDong)
                .sum();

        // 2. Select qualifying orders.
        // toList preserves encounter order of the List source.
        List<String> highValueIds = sales.parallelStream()
                .filter(s -> s.amountInDong() >= 100_000)
                .map(Sale::id)
                .toList();

        // 3. Group aggregation with standard collector.
        Map<String, Long> byCategory = sales.parallelStream()
                .collect(Collectors.groupingBy(
                        Sale::category,
                        Collectors.summingLong(Sale::amountInDong)
                ));

        // 4. Concurrent collector when group order is not needed.
        ConcurrentMap<String, Long> concurrentTotals =
                sales.parallelStream()
                        .collect(Collectors.groupingByConcurrent(
                                Sale::category,
                                Collectors.summingLong(Sale::amountInDong)
                        ));

        System.out.println("Total = " + total);
        System.out.println("High-value IDs = " + highValueIds);
        System.out.println("BOOK = " + byCategory.get("BOOK"));
        System.out.println(
                "TECH = " + concurrentTotals.get("TECH")
        );
    }
}
~~~

Expected output:

~~~text
Total = 1160000
High-value IDs = [S-001, S-002, S-004]
BOOK = 200000
TECH = 900000
~~~

Explanation:

1. `Sale` is a record with `String` and `long` fields; with no inner mutable objects, reading these values across multiple workers is safe.
2. `mapToLong(...).sum()` expresses aggregation better than manually managing a shared counter.
3. `highValueIds` preserves the encounter order of the original list.
4. `groupingBy` collects and merges by key without requiring callbacks to write to a shared `HashMap`.
5. `groupingByConcurrent` fits when group ordering is unneeded and a concurrent collector is desired. Do not assume it is always faster than `groupingBy`.
6. Do not print maps directly expecting a fixed key order; the example looks up specific keys instead.

When order count is small, the sequential `stream()` version can be simpler and faster. A correct result is not proof that a parallel configuration is optimal.

## 17. Common Mistakes and Fixes

| Issue | Why It Is Dangerous | Proper Approach |
|---|---|---|
| Using `parallel().forEach(list::add)` with `ArrayList` | Multiple workers mutate a non-thread-safe result container | Use `toList()` or an appropriate collector |
| Using `AtomicInteger` to assign element order | Callback order is nondeterministic | Use source indices or sequential processing |
| Modifying source collection inside `filter` | Violates non-interference | Separate modification, or use `removeIf` before/after |
| Using `findAny` when needing the first element | Does not guarantee encounter-first | Use `findFirst` on an ordered source |
| Using `forEach` to print a report in order | Actions may occur out of order | `forEachOrdered` or collect into ordered data |
| Calling `unordered()` while still expecting `limit(5)` to take the first five | Dropped encounter-order requirement | Do not use `unordered()` if order carries meaning |
| Using subtraction in `reduce` | Not associative | Choose a properly associative aggregation |
| Using a non-neutral identity | Can be applied repeatedly across branch splits | Pick contract-compliant identity/combiner |
| Passing a shared `StringBuilder` into `reduce` | Mutable state and improper sharing | Use `Collectors.joining()` |
| Using `groupingByConcurrent` and expecting per-group lists to stay ordered | Concurrent collector is unordered | Choose a collector with suitable ordering policies |
| Thinking `forEachOrdered` makes all callbacks sequential | Only orders the terminal action | Ensure preceding callbacks are stateless |
| Thinking more CPU cores guarantees speedup | Management overhead can exceed benefit | Benchmark on real workloads |
| Using parallel stream for unbounded blocking I/O | Hard to control pools, rate limits, timeouts | Design dedicated task/executor and concurrency bounds |

## 18. Checklist Before Choosing Parallel Streams

1. **Correctness:** Are callbacks stateless and non-interfering?
2. **Source:** Can the collection be modified by another thread during traversal?
3. **Result:** Is encounter order actually needed?
4. **Terminal operation:** Are `forEach`, `findAny`, `toList`, `reduce` appropriate for requirements?
5. **Reduction:** Are identity and combiner valid, and is the operation associative?
6. **Numeric types:** Can integers overflow or floating-point rounding differences affect outcomes?
7. **Data:** Is the source large enough and efficiently splittable?
8. **Workload nature:** CPU-bound or waiting on I/O, database, and network?
9. **Resources:** Is there risk of starving workers or contending with other work?
10. **Measurement:** Have you compared against a sequential pipeline on identical data and conditions?
11. **Testing:** Have you tested varying sizes, empty inputs, ordered/unordered sources, collected outputs, and repeated runs?
12. **Maintainability:** Is the parallel gain clear enough to justify added complexity and debugging effort?

## 19. Summary

- Parallel streams give the runtime an opportunity to split work, yet **do not guarantee faster execution**.
- *Encounter order*, callback execution order, and result order are three distinct concepts.
- `forEach` does not guarantee action order on parallel streams; `forEachOrdered` preserves encounter order for the terminal action when the source is ordered.
- `toList()` preserves element order of ordered sources and returns an unmodifiable list.
- `findFirst()` and `findAny()` serve two distinct requirements.
- `unordered()` removes ordering constraints; it is not a shuffle operation.
- Behavioral functions must avoid modifying the source and avoid depending on shared mutable state.
- Use collectors and associative aggregations with proper identities rather than writing into a shared collection.
- `groupingByConcurrent` can fit unordered aggregations, though it is not automatically faster or better for every problem.
- Be especially careful with stateful operations, blocking I/O, and floating-point arithmetic.
- Keeping sequential `stream()` is the right choice whenever evidence does not show parallelism pays off.

## Official References

- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [IntStream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html)
- [Collectors — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html)
- [Collector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collector.html)
- [BaseStream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/BaseStream.html)
- [Spliterator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Spliterator.html)
- [Collection — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html)
- [ForkJoinPool — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Executors — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html)

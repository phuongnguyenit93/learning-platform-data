# Splitting Sources, Processing, and Combining Results in Java Parallel Streams

> **Topic:** Java 8 — Parallel Streams. This lesson presents the `Stream`, `Spliterator`, `reduce`, and `collect` contracts still used in modern Java; it does not rely on implementation details or outdated techniques.

## 1. The big picture: split → process → combine

With a **sequential** Stream, elements are typically traversed through a pipeline by a single execution thread. With a **parallel** Stream, Java can **split the data source into chunks**, process those chunks across multiple tasks, and **combine partial results** to produce the final output.

~~~text
                 Ordered source: [1,2,3,4,5,6,7,8]
                               |
                         Split source
                    (Spliterator.trySplit)
                        /            \
                chunk A               chunk B
               [1,2,3,4]            [5,6,7,8]
                  |                     |
              process A             process B
                  |                     |
              sum A = 10            sum B = 26
                  \                     /
                   \--- combine: 10+26-/
                               |
                         result = 36
~~~

The diagram above is an **illustrative model**, not a work-splitting schedule guaranteed by Java. The JVM may split into a different number of chunks, uneven sizes, execute tasks on different threads, or process several chunks on the same thread. The exact splitting strategy is an implementation detail; **do not write logic assuming "there are always 2/4/8 branches"**.

Three responsibilities to distinguish:

1. **Split:** create data chunks that can be traversed independently, via the `Spliterator` mechanism.
2. **Process:** apply pipeline steps such as `filter`, `map`, `mapToInt`, or update a local result container.
3. **Combine/merge:** combine chunk results using an appropriate reduction/collector while respecting encounter order if required by the contract.

Example:

~~~java
int sum = IntStream.rangeClosed(1, 8)
        .parallel()
        .sum();  // 36
~~~

`parallel()` marks the pipeline to run in parallel mode. `sum()` is the terminal operation that performs the calculation; because integer addition is a suitable associative operation (within the value range considered in the example), chunks can be summed separately and added together.

**Parallel does not mean faster.** Splitting work, scheduling, combining results, maintaining order, and contention all have overhead. First ensure **correct results and contract compliance**, and only then measure performance.

## 2. Where is parallel enabled and when is the pipeline executed?

Common ways to create a parallel stream:

~~~java
list.parallelStream();            // Collection has this API since Java 8.
list.stream().parallel();         // Switches the mode of a stream pipeline.
IntStream.range(0, 100).parallel();
~~~

These three lines are **illustrative expressions** without a terminal operation and assume `list` is a collection.

- Streams are **lazy**: `map`, `filter`, and `parallel` usually only configure the pipeline; actual processing starts when a terminal operation such as `sum`, `collect`, `reduce`, or `forEach` is present.
- `parallel()` and `sequential()` set **the mode of the entire pipeline**, not "one step runs parallel, the next step runs sequential" like composing stages; the most recent mode choice governs when the pipeline executes.
- `isParallel()` reports the configured mode; it does **not** prove that the JVM used multiple CPUs during a calculation.
- A Stream object **can only be used for a single consumption**. Do not invoke two terminal operations on the same Stream; create a new stream from the source instead.
- `parallel()` does not automatically allocate one thread per element, does not turn a computation into an asynchronous API, and does not guarantee thread count or execution order.

Complete example of the same logic:

~~~java
int sequential = IntStream.rangeClosed(1, 8)
        .map(n -> n * n)
        .sum();

int parallel = IntStream.rangeClosed(1, 8)
        .parallel()
        .map(n -> n * n)
        .sum();

// Both equal 204.
~~~

The result is the sum of squares from 1 to 8, not a different result when parallel is enabled. Which thread processes element `n` and in what chronological order **does not affect the result**, because `map` is pure and `sum` has a valid combining operation.

## 3. Splitting the source: how does Spliterator work?

### 3.1. What is a Spliterator?

`java.util.Spliterator<T>` is an interface that supports **traversing elements** and **partitioning data into sub-parts**. It provides the data source for Streams, especially useful when a Stream runs in parallel.

Key methods:

| Method | Meaning |
| --- | --- |
| `tryAdvance(action)` | Attempts to traverse the next element, returning `true` if one exists; otherwise `false`. |
| `forEachRemaining(action)` | Traverses all remaining elements of the Spliterator. |
| `trySplit()` | If splittable, returns a new Spliterator covering **a portion** of the data; that portion is no longer covered by the original Spliterator. Returns `null` when it cannot split. |
| `estimateSize()` | Estimates the number of remaining elements; may be inaccurate if the source has no known size. |
| `characteristics()` | Flags describing the source's contracts, e.g. `ORDERED`, `SIZED`, `SUBSIZED`. |
| `getExactSizeIfKnown()` | Returns the exact size when the source is `SIZED`; otherwise returns `-1`. |

For an **`ORDERED`** Spliterator, a successful `trySplit()` must split off **a prefix** in encounter order, while what continues to be traversed from the original Spliterator is the remainder. That allows ordering-sensitive reductions/collectors to combine results properly.

**There is no guarantee of an exact 50/50 split.** `trySplit()` may return `null` or produce unbalanced chunks due to source structure, splitting cost, or runtime conditions. Being a splittable Spliterator does not mean every split is efficient.

### 3.2. Source characteristics affect splittability

| Spliterator characteristic | Meaning for parallel streams |
| --- | --- |
| `ORDERED` | Has an encounter order. Order-dependent computations must respect it. |
| `SIZED` | Exact remaining element count is known under contract conditions; the framework has more information for splitting. |
| `SUBSIZED` | Child Spliterators produced after splitting are also `SIZED` and `SUBSIZED`; convenient for splitting and allocation. |
| `IMMUTABLE` or `CONCURRENT` (of Spliterator) | Describes how source data may change; does **not** mean a collector's accumulator is thread-safe. |
| `DISTINCT` / `SORTED` | Can help optimize certain pipeline steps because the source already has the corresponding property. |

**Distinction:** `Spliterator.CONCURRENT` describes the source; `Collector.Characteristics.CONCURRENT` describes the accumulation operation. They are two **different** contracts and are not interchangeable.

For example, sources backed by an array or `ArrayList` are generally more favorable for partitioning than a source where splitting requires traversing many elements or reading from an I/O source. However, actual performance also depends on data size, pipeline, and workload, not just the collection name.

### 3.3. Manual splitting example to understand the principle

~~~java
List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5, 6, 7, 8);

Spliterator<Integer> remaining = numbers.spliterator();
Spliterator<Integer> prefix = remaining.trySplit();

List<Integer> reconstructed = new ArrayList<>();
if (prefix != null) {
    prefix.forEachRemaining(reconstructed::add);
}
remaining.forEachRemaining(reconstructed::add);

System.out.println(reconstructed);
// [1, 2, 3, 4, 5, 6, 7, 8]
~~~

This is an **illustrative snippet**, assuming `Arrays`, `List`, `Spliterator`, and `ArrayList` are imported. Because the source is an `ORDERED` `List`, splitting into prefix + remainder and traversing them in order reconstructs the original encounter order. Even if `trySplit()` returns `null`, the code still reads the entire source through `remaining`.

**Safety note:** Do not let two threads operate directly on **the exact same Spliterator object** without synchronization guarantees. When a split succeeds, each child Spliterator should be handed to its own task to traverse; behavior when the same Spliterator is split and traversed concurrently is undefined. The example program splits/traverses **sequentially** solely to illustrate the contract, not to simulate the parallel stream scheduler.

## 4. Processing: tasks execute a pipeline, not one thread per stage

Consider the pipeline:

~~~java
long count = numbers.parallelStream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10)
        .count();
~~~

This illustrative snippet assumes `numbers` is a `List<Integer>`. In **meaning**, the pipeline filters even numbers, multiplies by 10, and counts elements. However, you must not assume that `map` is always invoked: Java is permitted to **elide operations that do not affect the result** in certain optimized pipelines. Therefore, every lambda must be **stateless**, **non-interfering**, and not rely on mandatory side effects.

### 4.1. Stateless and non-interfering

**Stateless:** the result of `map`, `filter`, or callbacks does not depend on shared counters, thread scheduling, or mutable state changing between elements.

**Non-interfering:** do not modify a data source that does not support concurrent modification while the pipeline is traversing it; modifying the source can produce undefined results or errors.

Good example:

~~~java
List<Integer> squares = numbers.parallelStream()
        .map(n -> n * n)
        .collect(Collectors.toList());
~~~

Wrong example when the source is a shared `ArrayList`:

~~~java
List<Integer> result = new ArrayList<>();

numbers.parallelStream()
        .forEach(n -> result.add(n * n)); // UNSAFE
~~~

Both snippets are **illustrative**. `ArrayList.add` does not support multiple threads mutating the same List. `collect(Collectors.toList())` is appropriate because the framework manages separate accumulation containers and then merges them; **there is no need** for multiple threads to call `add` on a shared list.

Replacing `ArrayList` with `Collections.synchronizedList` may avoid races on specific operations, but it adds contention and **does not guarantee encounter order** for `forEach`. Do not use "already synchronized" as a reason to bypass Stream's reduction model.

### 4.2. Processing order is not the same as result order

With an ordered source like `List.stream()`, `collect(Collectors.toList())` means the result preserves encounter order even though processing tasks may run in different chronological orders. For instance:

~~~java
List<Integer> result = Arrays.asList(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 10)
        .collect(Collectors.toList());

// result has value [10, 20, 30, 40].
~~~

However, `parallelStream().forEach(System.out::println)` **does not guarantee print order**. `forEachOrdered` guarantees *action* order according to encounter order when the stream is ordered, though it may reduce parallel optimization opportunities and does not mean all upstream callbacks also run in that order.

## 5. Combining results: reduction must satisfy identity and associativity

Being able to split the source **is not enough**. To get correct results when merging chunks, the aggregation must be compatible with grouping in multiple ways.

### 5.1. Associativity

An operation `op` is associative if:

~~~text
(a op b) op c == a op (b op c)
~~~

Addition example:

~~~text
(1 + 2) + (3 + 4) = 10
1 + (2 + (3 + 4)) = 10
~~~

Thus Java can sum independent chunks and add the results. Conversely, **subtraction is not associative**:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

Do not write a parallel reduction where the programmer expects a left-to-right chain of subtractions:

~~~java
// Unsuitable if relying on consistent results across different groupings:
int wrong = numbers.parallelStream()
        .reduce(0, (a, b) -> a - b);
~~~

The snippet above **illustrates a design mistake**, not an example with fixed stdout. `reduce` is allowed to combine chunks in a tree rather than sequential evaluation order; subtraction makes the answer depend on grouping.

**Note on floating-point arithmetic:** `double` and `float` addition **is not strictly mathematically associative on computers** due to rounding. Parallel reduction may produce slight differences compared to sequential. For monetary amounts or calculations requiring strict precision, choose an appropriate representation, algorithm, and error policy; do not assume bit-for-bit identity.

### 5.2. Identity

With `reduce(identity, accumulator, combiner)`, the identity must be neutral for the combining operation. For addition it is `0`; for multiplication it is `1`.

~~~java
int total = numbers.parallelStream()
        .reduce(0, Integer::sum, Integer::sum);
~~~

In this example, both `accumulator` and `combiner` are `Integer::sum`; the result is the same for any valid grouping. The three-argument form is especially useful when the accumulation type differs from the input element type.

Do not set an identity like "initial balance 100" and add per branch if **100 should only be added once**: in a parallel reduction, the identity may be used as the starting point for **multiple chunks**, causing 100 to be added multiple times. If a fixed amount must be added once, compute the sum first and add that amount **after** the terminal reduction.

### 5.3. Accumulator and combiner compatibility

For `Stream<T>`, the overload:

~~~java
<U> U reduce(U identity,
             BiFunction<U, ? super T, U> accumulator,
             BinaryOperator<U> combiner)
~~~

is an **illustrative API signature**. In addition to identity and associativity, `combiner` must be compatible with `accumulator`. That means accumulating an element into `u` must be equivalent to combining `u` with the result of accumulating that element into the identity:

~~~text
combiner(u, accumulator(identity, t))
    is equivalent to accumulator(u, t)
~~~

Correct example, total string length:

~~~java
int totalLength = Stream.of("An", "Binh", "Chi")
        .parallel()
        .reduce(0,
                (length, word) -> length + word.length(),
                Integer::sum);

// totalLength = 2 + 4 + 3 = 9.
~~~

Do not use a combiner like `(a, b) -> a - b` or ignore `b`; sequential execution might still appear to produce the right answer because in some cases the combiner is not needed, but parallel execution will expose the bug.

## 6. Mutable reduction: collect and Collector's combiner

`collect` is commonly used to aggregate into a `List`, `Set`, `Map`, or statistical structure. For `Collector<T, A, R>`:

| Component | Responsibility | List example |
| --- | --- | --- |
| `supplier()` | Creates an empty, independent accumulation container | `ArrayList::new` |
| `accumulator()` | Adds an element to the container | `List::add` |
| `combiner()` | Merges two intermediate containers | `left.addAll(right); return left;` |
| `finisher()` | Transforms the container into the final result (if needed) | `Function.identity()` |
| `characteristics()` | Declares contracts such as `IDENTITY_FINISH`, `UNORDERED`, `CONCURRENT` | Collector-dependent |

### 6.1. Why does a plain ArrayList still work in parallel collect?

~~~java
List<String> words = Stream.of("a", "b", "c")
        .parallel()
        .collect(Collectors.toList());
~~~

The result is `[a, b, c]` because the Stream has an encounter order. This does **not mean** every thread mutates the same `ArrayList`. For a collector that does not declare concurrent reduction, the implementation can give each chunk its own container and then use the combiner to merge them. The exact internal organization is decided by the framework.

The **`Collector.Characteristics.CONCURRENT`** characteristic is the promise that the accumulator is safe when multiple threads accumulate into **a single container**. Concurrent reduction can only apply when the Stream runs in parallel, the collector is CONCURRENT, and **either the source is unordered or the collector is UNORDERED**. Do not manually attach `CONCURRENT` to a custom collector using `ArrayList.add` on a shared container.

### 6.2. Custom Collector example preserving encounter order

~~~java
Collector<Integer, List<Integer>, List<Integer>> myListCollector =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                });

List<Integer> result = numbers.parallelStream()
        .collect(myListCollector);
~~~

This is **illustrative code**, assuming `numbers` is a `List<Integer>` with `Collector`, `ArrayList`, and `List` imported. With an ordered source, the collector does not declare `UNORDERED`, and the combiner appends `right` after `left`; the resulting List preserves encounter order. The `Collector.of(supplier, accumulator, combiner)` factory automatically attaches `IDENTITY_FINISH` because the container itself is the final result.

**Do not write a combiner that drops half the data:**

~~~java
// WRONG: does not add elements from right.
(left, right) -> left
~~~

This is an illustrative lambda, not a complete program. The bug may be hard to spot when running sequentially or on small data, but when the source is split into multiple branches the result is incomplete.

### 6.3. Three-argument collect overload

Besides `collect(Collector)`, Stream also has:

~~~java
List<Integer> copied = numbers.parallelStream()
        .collect(ArrayList::new,
                List::add,
                List::addAll);
~~~

The three arguments are **supplier**, **accumulator**, and **combiner** as a `BiConsumer`. This is **illustrative code** with `numbers` of type `List<Integer>`, importing `java.util.ArrayList` and `java.util.List`. Unlike `Collector.of`, the combiner in this overload **does not return a container**; it mutates the left container.

Breaking it into parts can help understand:

~~~text
Task A: new ArrayList -> add(1),add(2) -> [1,2]
Task B: new ArrayList -> add(3),add(4) -> [3,4]
Combiner: listA.addAll(listB) -> [1,2,3,4]
~~~

This is still an example **illustrating a work-splitting plan**; the number of containers, when the combiner is called, and thread scheduling are not fixed.

### 6.4. groupingBy, toMap, and merging cost

Merging two list containers is much simpler than merging multiple large grouping Maps, because duplicate keys must be resolved. With `Collectors.groupingBy(key)`, parallel collect can incur significant Map merging cost. `groupingByConcurrent(key)` enables concurrent reduction when conditions allow and accepts **not maintaining element order within each group**.

Do not choose `groupingByConcurrent` just because it says concurrent: if business logic requires element order within each group, you must use a collector that preserves encounter order and evaluate the merging cost.

## 7. Runnable program: demonstrating split, process, and combine

Save as **ParallelSplitProcessMergeDemo.java**. The program uses Java 8 APIs and has a predictable result even if the runtime changes how tasks are split.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Spliterator;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class ParallelSplitProcessMergeDemo {
    public static void main(String[] args) {
        List<Integer> numbers = IntStream.rangeClosed(1, 8)
                .boxed()
                .collect(Collectors.toList());

        // Manual split to observe the ORDERED contract.
        Spliterator<Integer> remaining = numbers.spliterator();
        Spliterator<Integer> prefix = remaining.trySplit();
        List<Integer> reconstructed = new ArrayList<>();
        if (prefix != null) {
            prefix.forEachRemaining(reconstructed::add);
        }
        remaining.forEachRemaining(reconstructed::add);
        System.out.println("manual rejoin = " + reconstructed);

        // Parallel reduction using associative addition.
        int total = numbers.parallelStream()
                .reduce(0, Integer::sum);
        System.out.println("sum = " + total);

        // Process (map) then combine sum via specialized stream.
        int sumSquares = numbers.parallelStream()
                .mapToInt(n -> n * n)
                .sum();
        System.out.println("sumSquares = " + sumSquares);

        // Preserve encounter order of the List source.
        List<Integer> tens = numbers.parallelStream()
                .map(n -> n * 10)
                .collect(Collectors.toList());
        System.out.println("tens = " + tens);

        // Custom collector: accumulate and merge local Lists.
        Collector<Integer, List<Integer>, List<Integer>> myCollector =
                Collector.of(
                        ArrayList::new,
                        List::add,
                        (left, right) -> {
                            left.addAll(right);
                            return left;
                        });

        List<Integer> collected = numbers.parallelStream()
                .collect(myCollector);
        System.out.println("custom list = " + collected);

        // Merge counts: each number falls into one branch.
        Map<Boolean, Long> counts = numbers.parallelStream()
                .collect(Collectors.partitioningBy(
                        n -> n % 2 == 0,
                        Collectors.counting()));
        System.out.println("even = " + counts.get(true)
                + ", odd = " + counts.get(false));
    }
}
~~~

Compile with JDK 17+ targeting Java 8 API and language level:

~~~bash
javac --release 8 ParallelSplitProcessMergeDemo.java
java ParallelSplitProcessMergeDemo
~~~

**Exact stdout:**

~~~text
manual rejoin = [1, 2, 3, 4, 5, 6, 7, 8]
sum = 36
sumSquares = 204
tens = [10, 20, 30, 40, 50, 60, 70, 80]
custom list = [1, 2, 3, 4, 5, 6, 7, 8]
even = 4, odd = 4
~~~

### Why doesn't the output depend on the processing schedule?

- `manual rejoin` splits an ordered Spliterator; the split-off portion is the prefix. The program rejoins the prefix then the remainder, preserving the original order. Even if it cannot split, the full list is still reconstructed.
- `sum` and `sumSquares` use integer addition with small values, without overflow; the result does not depend on how branches are split.
- `tens` preserves encounter order because the source is an ordered List, `map` does not change order, and `Collectors.toList` collects in encounter order.
- `custom list` has a combiner that preserves left → right order and does not declare `UNORDERED`.
- `partitioningBy` creates both `true` and `false` branches; it counts four even and four odd numbers. The program accesses by key rather than printing the entire Map in an unguaranteed order.
- The program does not print thread names or event order inside `forEach`, because those do not have fixed stdout.

## 8. Encounter order and computations that hinder parallelism

A Stream can be **ordered** or **unordered**, depending on the source and pipeline operations. `List` and arrays produce sources with an encounter order; `HashSet` does not guarantee a business-meaningful encounter order. `sorted()` imposes a sorted order; `unordered()` allows dropping the ordering constraint if the problem does not need it.

| Operation | Things to remember when running parallel |
| --- | --- |
| `map`, `filter` | Usually fit partitioning well if callbacks are pure, stateless, and non-interfering. |
| `sum`, `count` | Can be aggregated from chunks; avoid relying on side effects in upstream lambdas. |
| `reduce` | Combiner must have valid identity/associativity/compatibility. |
| `collect(toList())` | On an ordered stream, the result preserves encounter order even when processed in branches. |
| `distinct()` | On an ordered stream, must retain the first duplicate in encounter order; may require costly synchronization/buffering. |
| `sorted()` | Must collect/sort across the appropriate output scope, which can cost memory and reprocessing. |
| `limit(n)`, `skip(n)` | On an ordered parallel stream, must identify elements at exact positions, which can reduce splitting efficiency. |
| `findFirst()` | Must respect encounter order when present; may limit parallel optimizations. |
| `findAny()` | Allowed to pick any element, so results can be non-deterministic on a parallel stream. |
| `forEach()` | Does not guarantee action execution order. |
| `forEachOrdered()` | Executes actions in encounter order on an ordered stream; may trade off performance. |

**Do not arbitrarily add `unordered()`** if the result must preserve input order, such as building a UI, exporting sequential data, or selecting "the first appearing record". Conversely, if only an unordered unique set is needed, dropping the ordering constraint can help the framework optimize in some cases.

### 8.1. A common misconception about forEachOrdered

~~~java
numbers.parallelStream()
        .map(n -> expensiveTransform(n))
        .forEachOrdered(System.out::println);
~~~

This is **illustrative code**, assuming a pure `expensiveTransform`. `forEachOrdered` guarantees the **order of print actions** with an ordered source; it does not mean calls to `expensiveTransform` all happen in that order or on a single thread.

### 8.2. Avoid guessing based on Map/Set

When collecting to a `Set` or `Map` without ordering guarantees, do not rely on the result's `toString()` to infer merge scheduling. Test contents using set operations or by key rather than checking an accidentally observed print order.

## 9. Practical mistakes

### Mistake 1 — Assuming parallel is always better than sequential

With small data, cheap callbacks, hard-to-split sources, or expensive combiners, the overhead of fork/join, container allocation, and synchronization can exceed the benefit. Start with a clear pipeline and benchmark with representative data.

### Mistake 2 — Unbalanced source splitting and expecting linear scaling

`Spliterator.trySplit()` may split unevenly or fail to split. A task receiving most of the data becomes a bottleneck. When providing custom Stream/Spliterator sources, `trySplit()` cost and chunk balance are critical factors.

### Mistake 3 — Using an accumulator with shared mutable state

~~~java
List<Integer> output = new ArrayList<>();
numbers.parallelStream().forEach(output::add); // WRONG
~~~

Do not let multiple threads write to an `ArrayList` outside the pipeline. Replace with `collect(Collectors.toList())`, `toArray()`, or a contract-compliant reduction.

### Mistake 4 — Combiner drops data or merges in the wrong order

~~~java
// WRONG: discards all results from right.
(left, right) -> left
~~~

Or merging `right` before `left` when encounter order preservation is required can also corrupt the output list. In parallel streams, the combiner is not a "rarely used" callback; it is an essential part of merging.

### Mistake 5 — Non-associative combining operation

`reduce(0, (a,b) -> a-b)` is unsuitable for parallel reduction based on subtraction. Use an associative aggregation or switch to an intentionally sequential algorithm.

### Mistake 6 — Non-neutral identity value

~~~java
// WRONG if the goal is sum of numbers + 100 exactly once:
int x = numbers.parallelStream().reduce(100, Integer::sum);
// Fix: total = numbers.parallelStream().reduce(0, Integer::sum) + 100;
~~~

The identity may be applied across multiple branches. It must be the true identity element of the associative operation.

### Mistake 7 — Concluding thread count equals element count

Parallelism is not a "one element = one thread" model, nor does it guarantee common pool size or a specific worker schedule. JDK implementations typically use fork/join (often `ForkJoinPool.commonPool()`) for parallel streams, but applications should not depend on worker names or counts from a given run.

### Mistake 8 — Using blocking I/O in the common parallel stream without accounting for resources

Parallel streams are convenient for independently splittable CPU-bound work, not a default tool for thousands of connections waiting on network/DB. Blocking tasks can hold workers and impact other work sharing the pool. For I/O, consider concurrency APIs or appropriate concurrency limits; if there are specific executor/pool requirements, choose an appropriate coordination mechanism rather than relying on Stream's unguaranteed thread behavior.

### Mistake 9 — Modifying the source while traversing

Do not `add`/`remove` on a source `ArrayList` while a pipeline processes from that source. This violates non-interference and can cause `ConcurrentModificationException` or abnormal results. Lock or snapshot the source per application design if concurrent data modification is needed.

### Mistake 10 — Assuming every aggregation produces bit-for-bit identical results

`double` sums can vary due to rounding order; `Map`/`Set` have no default ordering; `findAny` can return different values. Test against **the result contract**, not incidental details of a run.

### Mistake 11 — Creating side effects in map/peek and expecting them to definitely run

Stream is allowed to omit operations that do not affect the terminal result when provable. `peek` is better suited for debugging support than mandatory business logic. If external data writes are needed, do not use upstream callbacks as a mechanism to guarantee once-per-element side effects.

### Mistake 12 — Assuming the result after collect is always thread-safe

A collector can execute safely in parallel thanks to multiple local containers, but the **returned** List/Map is not necessarily safe for multiple threads to mutate concurrently afterward. Thread safety of the reduction process and thread safety of the final object are two separate concerns.

## 10. When should parallel streams be used?

More suitable when:

1. **The source is sufficiently large and splits efficiently**, such as arrays, `ArrayList`, `IntStream.range(...)`.
2. **Each element's processing is relatively substantial**, independent, and CPU-bound.
3. **There are no shared side effects**, and callbacks are stateless and non-interfering.
4. **The terminal reduction/collector has a valid combining operation** and reasonable combine cost.
5. **Ordering requirements are not overly expensive** or ordering is not needed.
6. **The environment has adequate CPU resources**, without heavy contention from other workloads.

Reconsider or avoid when:

- The source is too small or the pipeline is very cheap.
- Work depends on prior element data and must be sequential.
- There is heavy blocking I/O, locking, or mutation of shared state.
- Entire output is needed in strict order with expensive stateful operations.
- Combiner on large structures costs nearly as much as or more than the main work.

**Reasonable evaluation approach:** verify identical results between sequential and parallel, test empty and boundary cases, and run benchmarks with warm-up that represent production load. JMH can be used for careful measurement. Do not conclude speedup from a single `System.currentTimeMillis()` measurement, nor assume doubling core count halves execution time.

## 11. Practice exercises and answers

**Exercise 1.** Why can `IntStream.rangeClosed(1, 100).parallel().sum()` produce the right result without knowing how many chunks were split?

**Answer:** Because addition has identity `0` and is associative; groups are summed and then merged with addition. The result is `5050` regardless of the split/merge tree structure.

**Exercise 2.** What does `trySplit()` on an `ORDERED` Spliterator return? Is it guaranteed to split evenly in half?

**Answer:** If splitting succeeds, the new Spliterator covers a **prefix** of elements; the original object retains the remainder. There is no guarantee of an exact half split and it may return `null`.

**Exercise 3.** Why is `parallelStream().forEach(sharedArrayList::add)` unsafe while `parallelStream().collect(toList())` is a valid way to aggregate?

**Answer:** `forEach` on a shared List causes unsynchronized concurrent updates; `collect` manages accumulation and combining under the Collector contract, without requiring the caller to share a mutable List.

**Exercise 4.** Given ordered source `[1,2,3,4]`, what does `parallelStream().map(n -> n*2).collect(toList())` return?

**Answer:** `[2,4,6,8]`. The callback execution order may differ, but the collect result must match encounter order.

**Exercise 5.** A collector has accumulator `List::add` on `ArrayList` and combiner `(left,right) -> left`. Why is it wrong?

**Answer:** When parallel execution has multiple containers, the combiner drops all elements from `right`; it violates the reduction contract.

**Exercise 6.** Why is `reduce(100,Integer::sum)` not a reliable way to add 100 exactly once to the sum?

**Answer:** `100` is not the identity for addition and can be used to initialize multiple chunks. You must use `reduce(0,Integer::sum) + 100`.

**Exercise 7.** When is `groupingByConcurrent` useful and what is the trade-off?

**Answer:** When grouping by key and concurrent accumulation can reduce Map merging cost; however, a concurrent/unordered collector does not guarantee preserving the encounter order of elements within each group.

**Exercise 8.** Should parallel performance be evaluated by printing the thread name for each element?

**Answer:** No. Console printing introduces side effects, synchronization, and alters workload cost; thread names/counts do not reflect real speed and are not a contract. Verify results and benchmark with a representative workload.

## 12. Summary to remember

- **Splitting sources:** `Spliterator.trySplit()` can divide a source into chunks; there is no guarantee on chunk count or balanced sizes. With an `ORDERED` source, the split-off part is a prefix.
- **Processing:** pipeline operations run on data chunks via framework-managed tasks; callbacks should be **stateless** and **non-interfering**.
- **Combining:** `reduce` and `collect` require proper **identity**, **associativity**, and **combiner compatibility**; correctness cannot be inferred from running sequentially.
- **Ordering:** actual processing may not happen in original chronological order, but outputs of operations with encounter-order contracts must still preserve it. Do not infer order from `forEach` or unguaranteed Map/Set order.
- **Mutable collections:** use `collect` instead of concurrently modifying an external container in `forEach`; do not attach `CONCURRENT` to non-thread-safe accumulators.
- **Performance:** parallel is not automatically faster. Pick easily splittable sources, independent processing, and cheap combining; measure with real data.
- These `parallel()`, `Spliterator`, `reduce`, and `collect` mechanisms have existed since **Java 8** and still apply in current Java.

### Official documentation

- [Oracle Java SE 8 — package java.util.stream: parallelism, reduction, and ordering](https://docs.oracle.com/javase/8/docs/api/java/util/stream/package-summary.html)
- [Oracle Java SE 25 — java.util.stream: parallelism, reduction, concurrency, ordering](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 25 — Spliterator: trySplit, SIZED, and SUBSIZED](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html)
- [Oracle Java SE 25 — Stream: reduce, collect, forEachOrdered](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 25 — Collector: supplier, accumulator, combiner, and finisher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html)

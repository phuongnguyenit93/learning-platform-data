# Collection.stream() and Collection.parallelStream() in Java

## 1. Two Ways to Create a Stream from a Collection

Since Java 8, the `java.util.Collection<E>` interface has two important default methods to turn a **Collection source** into a Stream pipeline:

```java
Stream<E> stream()
Stream<E> parallelStream()
```

- `collection.stream()` returns a **sequential Stream**: the pipeline is configured to process sequentially when a terminal operation is called, unless you explicitly change the mode.
- `collection.parallelStream()` returns a **possibly parallel Stream**: the pipeline is placed in parallel mode and can split work into parts for concurrent processing when a terminal operation is present.
- Neither **copies the Collection** into a new list just because you call the method. They create a Stream with the **Collection as its source**.
- Both use a model of **lazy intermediate operations** such as `filter`, `map`, `sorted`, and `distinct`; data traversal work typically starts when a terminal operation such as `collect`, `sum`, `reduce`, or `forEach` is invoked.
- Both allow writing the same style of pipeline. **Parallel mode is an execution strategy**, not a different output data type, nor does it automatically guarantee faster execution or safety for arbitrary side effects.

Example:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5, 6);

List<Integer> sequential = numbers.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .collect(Collectors.toList());

List<Integer> parallel = numbers.parallelStream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .collect(Collectors.toList());

System.out.println(sequential); // [4, 16, 36]
System.out.println(parallel);   // [4, 16, 36]
```

`numbers` is a `List` with a defined **encounter order**; `filter` and `map` are pure transformations, and the `toList()` collector preserves encounter order when the stream is ordered. Therefore, the result in both cases is the same ordered list. However, when running in parallel, **the actual order in which callbacks are invoked and which thread executes each callback are not guaranteed to match sequential execution**.

**Foundational rule:** before choosing `parallelStream()`, make sure the code is **correct in its results, independent across elements, and non-interfering with the source**. Only then measure whether parallel mode yields real performance improvements.

## 2. Where Does `Collection.stream()` Sit in the Collection Framework?

`Collection<E>` is the parent interface of collection types such as `List<E>`, `Set<E>`, `Queue<E>`, and `Deque<E>`. These types can use `stream()`/`parallelStream()` provided the implementation honors the contract.

```java
List<String> list = Arrays.asList("Java", "Kotlin");
long listCount = list.stream().count(); // 2

java.util.Set<String> set =
        new java.util.LinkedHashSet<>(list);
long setCount = set.parallelStream().count(); // 2
```

Do not confuse **Collection** with **Map**:

```java
java.util.Map<String, Integer> points =
        new java.util.HashMap<>();

points.put("A", 10);
points.put("B", 20);

// Map does not directly extend Collection:
// points.stream(); // DOES NOT COMPILE

// Choose the appropriate view:
long entries = points.entrySet().stream().count();
long keys = points.keySet().parallelStream().count();
long values = points.values().stream().count();
```

`Map.entrySet()`, `keySet()`, and `values()` return Collection views of the Map. Choosing a view expresses **whether you want to traverse entries, keys, or values**, not just sequential vs. parallel processing.

### 2.1. A Stream Is a *Processing View*, Not a New Collection

```java
List<String> names = new java.util.ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));

java.util.stream.Stream<String> stream = names.stream();
```

At this point, `stream` is not a second `List` pre-populated with three elements. It describes the source and traversal plan. You do not call `stream.add(...)` as on a Collection. If you need independently stored results, use a terminal operation:

```java
List<String> copy = names.stream()
        .collect(Collectors.toList());
```

`copy` is a List created by the collector. However, this is a **shallow copy** of the elements; mutable element objects are not automatically deep-copied.

### 2.2. The Method Name Does Not Determine the Specific Element Type

`Collection<E>.stream()` returns `Stream<E>`. For example:

- `List<String>` → `Stream<String>`.
- `Set<Integer>` → `Stream<Integer>`.
- `Collection<Order>` → `Stream<Order>`.

You cannot cast a `Stream<Order>` to `Stream<String>` to transform data. To change the element type, use `map` according to the contract:

```java
List<Integer> sizes = Arrays.asList("Java", "Go").stream()
        .map(String::length)
        .collect(Collectors.toList()); // [4, 2]
```

If you need to process large numbers of integers, `mapToInt` and `IntStream` can avoid intermediate boxing in specific computations.

## 3. Sequential Stream: Easier to Understand and More Predictable by Default

With `stream()` on a `List` that has an encounter order, when processing sequentially, the pipeline normally passes through elements in the source's order:

```java
List<String> items = Arrays.asList("a", "b", "c");

items.stream()
        .map(String::toUpperCase)
        .forEach(System.out::println);
```

With the List source in the example, the output in order is:

```text
A
B
C
```

`forEach` on a sequential pipeline can be used to illustrate simple behavior. However, with a source that **has no encounter order**, even during sequential processing you cannot infer a business order if the collection does not promise to provide one.

### 3.1. Not Every Set Is Like a List in Ordering

- `ArrayList` and `LinkedList` have element order according to the List.
- `LinkedHashSet` maintains encounter/insertion order per its contract.
- `TreeSet` maintains sorted order according to its comparator/natural ordering.
- `HashSet` **does not guarantee an encounter order** suitable for logic that requires ordering.
- Concurrent collections may have different spliterator characteristics and consistency rules.

If you need stably ordered results, **choose a collection with an ordering contract**, use `sorted` with an appropriate comparator, or use a collector with a well-defined ordered result. Do not rely on the incidental observed order of a `HashSet`.

### 3.2. Sequential Does Not Mean You Can Interfere with the Collection

The following snippet is an anti-pattern:

```java
List<Integer> source = new java.util.ArrayList<>(
        Arrays.asList(1, 2, 3, 4));

// DO NOT: mutate the source from a callback during traversal.
// source.stream()
//       .peek(source::remove)
//       .collect(Collectors.toList());
```

With a non-concurrent Collection source, modifying the source while a terminal operation is executing can cause errors or incorrect results. **Non-interference** applies to both sequential and parallel streams, not just when multiple threads are involved.

## 4. Parallel Stream: Declares Parallel Mode, Not Threads

`parallelStream()` creates a Stream with **parallel execution mode**. When a terminal operation runs, the implementation may partition data into multiple chunks and process/combine results using a mechanism suited to the `Spliterator` and the operations in the pipeline.

```java
List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5);

boolean parallelMode = numbers.parallelStream().isParallel();
// parallelMode == true

boolean sequentialMode = numbers.stream().isParallel();
// sequentialMode == false
```

`isParallel()` only reports **the selected mode**. It **does not measure** how many threads are actually processing, nor does it prove the pipeline has a speed advantage.

### 4.1. Parallel Does Not Mean Asynchronous

`parallelStream()` is not a `CompletableFuture` API and does not by default return a background job for you to retrieve results later. With ordinary terminal operations like `sum()` or `collect()`, the call still completes before returning a value to the caller:

```java
long total = numbers.parallelStream()
        .mapToLong(Integer::longValue)
        .sum();

System.out.println(total); // 15
```

The JDK typically executes parallel streams using a fork/join mechanism suited to the runtime, which may use the caller's thread and worker threads. You should not build logic that depends on a specific thread count, worker names, scheduling order, or an exact thread pool in every deployment context.

### 4.2. Parallel Does Not Mean Multiple CPUs Must Be Active

A stream in parallel mode may process part of the work in a nearly sequential manner, especially with small sources, fast operations, or constrained processing resources. Do not use `isParallel()` as a measure of speed.

### 4.3. Parallel Execution Is Allowed to Differ in Callback Order

```java
numbers.parallelStream()
        .map(n -> {
            System.out.println("mapping " + n);
            return n * 2;
        })
        .collect(Collectors.toList());
```

This is an example for observation; **there is no deterministic stdout for the `mapping` lines**. Even though the result list still follows encounter order, logs may appear out of order. In real code, side effects inside `map`/`peek` are usually not an appropriate design.

## 5. Where Exactly Do `stream()` and `parallelStream()` Differ?

| Property | `collection.stream()` | `collection.parallelStream()` |
| --- | --- | --- |
| Initial mode | Sequential | Parallel |
| Result type | `Stream<E>` | `Stream<E>` |
| Source | Same Collection | Same Collection |
| Intermediate operations | Lazy | Lazy |
| When are elements evaluated? | When an appropriate terminal operation is invoked | When an appropriate terminal operation is invoked |
| Always preserves result encounter order? | Per source and operation contract | Per source and operation contract, even if callbacks run in a different order |
| Thread executing callbacks | Typically the same thread traversing sequentially | May be multiple threads |
| Automatically makes Collection thread-safe? | No | **No** |
| Automatically deep-copies data? | No | No |
| Guaranteed to be faster? | Not claimed | **No** |
| Can call `filter/map/reduce/collect`? | Yes | Yes |
| Can switch mode after creation? | `parallel()` | `sequential()` |

The key point is that **these are two entry points to the same Stream model**. Changing how the Stream is created does not change the business semantics of `filter`, `map`, or `reduce`, but it can expose bugs in callbacks that use shared mutable state.

## 6. Switching Mode with `parallel()` and `sequential()`

You are not forced to choose the mode only at the Stream creation method. `BaseStream` also provides:

```java
Stream<T> parallel()
Stream<T> sequential()
boolean isParallel()
```

Example:

```java
List<Integer> numbers = Arrays.asList(1, 2, 3, 4);

boolean a = numbers.stream()
        .parallel()
        .isParallel(); // true

boolean b = numbers.parallelStream()
        .sequential()
        .isParallel(); // false

boolean c = numbers.stream()
        .parallel()
        .sequential()
        .isParallel(); // false
```

**Important rule:** the mode used when executing the pipeline is determined by the last relevant configuration; Java does not promise that a pipeline runs the first half sequentially and the second half in parallel just because you wrote `stream().map(...).parallel().filter(...)`.

Example:

```java
long sum = numbers.stream()
        .map(n -> n * 2)
        .parallel()
        .filter(n -> n > 4)
        .mapToLong(Integer::longValue)
        .sum();
```

`parallel()` changes the pipeline's mode; it **does not insert a processing stage that acts as an explicit barrier separating two groups of callbacks**. If you want a mandatory sequential phase followed by a parallel phase on materialized data, you must **create an explicit boundary with a terminal operation + new source** and evaluate the memory/lifecycle cost.

### 6.1. Do Not Reuse the Same Stream After a Terminal Operation

```java
Stream<Integer> stream = numbers.stream();
long count = stream.count();

// INVALID under the single-use model:
// stream.parallel().reduce(0, Integer::sum);
```

The right way is to create a new Stream:

```java
long count = numbers.stream().count();
int sum = numbers.parallelStream().reduce(0, Integer::sum);
```

A Collection can serve as the source for multiple new Streams when appropriate, but **each Stream object is consumed by only one pipeline**.

## 7. Encounter Order and Result Ordering

**Encounter order** is the contractual order provided by the Stream source. It is distinct from **callback execution order**.

### 7.1. Parallel `collect(toList())` Can Preserve Source Order

```java
List<Integer> input = Arrays.asList(5, 1, 4, 2, 3);

List<Integer> result = input.parallelStream()
        .map(n -> n * 10)
        .collect(Collectors.toList());

// result = [50, 10, 40, 20, 30]
```

`List` has an encounter order; `map` preserves logical order; Java 8's `toList()` collector respects the encounter order of an ordered stream. However, whether the mapper processes `5` before or after `1` is not a guaranteed order.

### 7.2. `forEach` Can Break Observed Order

```java
input.parallelStream()
        .forEach(System.out::println);
```

The output contains the processed elements, but **print order is not guaranteed**. Do not write a fixed expected stdout for this snippet.

If you need side effects in encounter order:

```java
input.parallelStream()
        .forEachOrdered(n -> System.out.println("item=" + n));
```

When the source is the `List` above, the line order will be:

```text
item=5
item=1
item=4
item=2
item=3
```

`forEachOrdered` guarantees actions follow encounter order (if the stream is ordered), but **may reduce parallelism benefits**. It does not turn all upstream callbacks into sequential or single-thread execution.

### 7.3. `unordered()` Allows Dropping Order Constraints

When order **truly does not matter**, you can call:

```java
long unique = input.parallelStream()
        .unordered()
        .distinct()
        .count();
```

`unordered()` allows the pipeline to avoid maintaining encounter order in subsequent stages. In some cases, this can reduce the cost of `distinct`, `limit`, or order-sensitive operations. However, `unordered()` **does not alter the Collection's contents**, does not automatically yield better performance in every case, and can change semantics if you expect `findFirst` or a specific prefix.

**Do not use `unordered()` just to "make it faster" when the business result actually requires ordering.**

### 7.4. `findFirst` vs. `findAny`

```java
Optional<Integer> first = input.parallelStream()
        .filter(n -> n > 2)
        .findFirst(); // Optional[5]

Optional<Integer> any = input.parallelStream()
        .filter(n -> n > 2)
        .findAny();
```

`findFirst` must return the first matching element in `input`'s encounter order — here, 5. `findAny` is allowed to return **any matching element**, so you cannot conclude it will be 5, 4, or 3 on every run.

When the first element is not required, `findAny` can give parallel execution more room to optimize. Do not treat `findFirst` and `findAny` as synonyms.

## 8. Why Can a Parallel Stream Be Faster?

Splitting an independent computation into parts can reduce completion time **if** the workload is large enough, the source splits efficiently, CPU resources are available, and splitting/combining overhead is smaller than the gain.

You can picture a sum as:

```text
Source: [1, 2, 3, 4, 5, 6, 7, 8]

Part A: [1, 2] -> partial sum 3
Part B: [3, 4] -> partial sum 7
Part C: [5, 6] -> partial sum 11
Part D: [7, 8] -> partial sum 15

Combine: 3 + 7 + 11 + 15 = 36
```

This is a **conceptual** diagram, not a guarantee that an implementation splits into exactly four groups. Parallel Streams use `Spliterator` and the implementation's scheduling strategies to partition data.

Favorable conditions generally include:

- A source with many elements that can be split relatively evenly.
- Per-element computation that is **independent, side-effect-free**, and heavy enough to outweigh overhead.
- A terminal operation supporting **associative reduction** or a collector that combines results safely.
- Not too many stateful/ordered bottlenecks.
- The machine has real CPU resources available for the work, without heavy contention from other tasks.
- The application does not require a specific callback execution order.

However, **there is no universal element-count threshold** for deciding to use parallel. One million very cheap additions can behave completely differently from one thousand CPU-heavy computations; source size is only one factor.

### 8.1. What Overhead Can Make Parallel Slower?

- Splitting work (`splitting`).
- Task scheduling and worker coordination.
- Combining intermediate results (`combining`).
- Buffering to preserve encounter order, especially with `sorted`, `distinct`, or ordered `limit`.
- Contention when multiple callbacks lock or touch shared state.
- GC pressure or memory bandwidth when materializing intermediate results.
- Unbalanced workload across split chunks.

Therefore, do not automatically replace every `stream()` with `parallelStream()`.

## 9. The Role of `Spliterator` in Performance

A Stream backed by a Collection is driven by a `Spliterator` or equivalent mechanism provided by the implementation. `Spliterator` describes how to traverse elements and the ability to **split the source into independent parts**.

Characteristics that can assist optimization:

| `Spliterator` characteristic | General meaning |
| --- | --- |
| `SIZED` | The source knows the exact number of remaining elements per contract |
| `SUBSIZED` | Split parts carry accurate size information |
| `ORDERED` | The source has an encounter order |
| `DISTINCT` | The source has distinct elements per contract |
| `SORTED` | The source has a sorted order |
| `IMMUTABLE` | The source conforms to immutability characteristics during traversal |
| `CONCURRENT` | The source supports concurrent modification per contract |
| `NONNULL` | The source guarantees elements are non-null |

`ArrayList` is typically favorable for splitting by index ranges. Some linked structures or sources whose Spliterators are hard to split evenly may not achieve similar parallel gains. Even so, performance also depends on the computation, data size, memory, implementation, and CPU environment.

**Do not use a collection's name alone to conclude absolutely that "parallel will be fast" or "cannot be parallelized."** Concrete benchmarks and source characteristics determine the outcome.

### 9.1. `spliterator()` Is Not a Way to View "a Copy of the Data"

```java
Spliterator<Integer> splitter = input.spliterator();
boolean sized = splitter.hasCharacteristics(Spliterator.SIZED);
```

This snippet requires importing `java.util.Spliterator`. A Spliterator is a traversal/splitting mechanism, not a copied List. With a mutable Collection, do not attempt to modify the source once a spliterator has started traversing unless there is an appropriate concurrency contract.

### 9.2. Concurrent and Non-Concurrent Sources Differ

`ConcurrentHashMap` and concurrent collections have specialized contracts for concurrent interaction and visibility. However, **having a concurrent source** does not make callbacks that access **unsynchronized external variables** thread-safe.

Conversely, `ArrayList.parallelStream()` can still run safely when **the ArrayList is not modified during traversal** and callbacks are independent/stateless. You do not need to convert every List into a concurrent collection just to call `parallelStream()`.

## 10. The Biggest Risk: Side Effects and Shared Mutable State

### 10.1. Anti-Pattern: Adding to the Same ArrayList from Parallel forEach

```java
List<Integer> source = Arrays.asList(1, 2, 3, 4, 5, 6);
List<Integer> results = new ArrayList<>();

// DO NOT:
// source.parallelStream()
//       .map(n -> n * 2)
//       .forEach(results::add);
```

`ArrayList` does not support concurrent updates from multiple threads like this. Results may drop elements, corrupt structure, or throw errors. Even if a single run looks "right," that is not proof the code is safe.

**The right way when you want to build a result list:**

```java
List<Integer> results = source.parallelStream()
        .map(n -> n * 2)
        .collect(Collectors.toList());
```

Collectors are designed to accumulate and combine results in line with the Stream model; you do not need to manually coordinate a shared `ArrayList` inside callbacks.

`Collectors.toList()` does not promise a specific List implementation or specific mutability in the API contract. If an `ArrayList` is truly required, you can use `toCollection(ArrayList::new)`:

```java
List<Integer> results = source.parallelStream()
        .map(n -> n * 2)
        .collect(Collectors.toCollection(ArrayList::new));
```

The collector can create local containers and combine them properly, instead of letting concurrent callbacks access the same unsynchronized `results` variable.

### 10.2. Anti-Pattern: Shared Mutable Counter

```java
int[] counter = {0};

// DO NOT:
// source.parallelStream().forEach(n -> counter[0]++);
```

`counter[0]++` is not an atomic operation. If multiple workers run concurrently, the final value can be smaller than the element count. In an optimizable pipeline, a side effect placed inside an intermediate operation may even be elided.

**The right way to count:**

```java
long count = source.parallelStream().count();
```

To compute a sum:

```java
int sum = source.parallelStream()
        .mapToInt(Integer::intValue)
        .sum();
```

Or use `reduce(0, Integer::sum)`. Do not create an `AtomicInteger` just as a simple replacement for `sum()` when the goal is aggregation; atomics can add unnecessary contention.

### 10.3. Adding `synchronized` Does Not Turn a Bad Design into a Good One

You could lock a List or use a concurrent collection for side effects, but contention can erase any parallel advantage, and results may still lack the order the business logic expects. **Refactoring into a side-effect-free computation + collector/reduction** is usually clearer and more efficient.

### 10.4. Execution Does Not Guarantee Every Callback Is Called

Certain optimizations can skip stages that do not affect the terminal result:

```java
long count = source.parallelStream()
        .peek(System.out::println)
        .count();
```

`peek` might print nothing if the source size is known and `count()` is computed directly. This is **valid** under the Stream API. Do not use `peek` as a mandatory logging mechanism, audit trail, database update, or business notification.

**Safety rule:** predicates and mappers should be **non-interfering** and mostly **stateless**. Do not build correctness on the order, count, or thread invoking each callback unless the specific operation has that contract.

## 11. Safe Reduction for Both Sequential and Parallel

`reduce` fits aggregations well when the operator is **associative** and has an appropriate identity element.

### 11.1. Correct Example: Sum of Integers

```java
int seqSum = Arrays.asList(1, 2, 3, 4)
        .stream()
        .reduce(0, Integer::sum);

int parSum = Arrays.asList(1, 2, 3, 4)
        .parallelStream()
        .reduce(0, Integer::sum);

// seqSum = 10, parSum = 10.
```

For integer addition within the example's range, how numbers are grouped does not change the result. `0` is a valid identity.

### 11.2. Incorrect Example: Using Subtraction as an Associative Reduction

```java
int questionable = Arrays.asList(1, 2, 3, 4)
        .parallelStream()
        .reduce(0, (left, right) -> left - right);
```

Subtraction is **not associative**: `(a - b) - c` is generally not equal to `a - (b - c)`. A parallel reduction may group parts differently from sequential execution; **you should not expect a fixed answer matching sequential folding**. Change the computation to match the intent; if you want the negated sum, compute the sum and negate it:

```java
int negativeSum = -Arrays.asList(1, 2, 3, 4)
        .parallelStream()
        .mapToInt(Integer::intValue)
        .sum(); // -10
```

This example illustrates why associativity is required. For floating-point numbers, summing many values can also differ slightly when grouped in different orders due to rounding; determine numerical requirements before parallelizing.

### 11.3. Three-Argument Reduce Requires a Consistent Combiner

```java
int totalLength = Arrays.asList("a", "bb", "ccc")
        .parallelStream()
        .reduce(
                0,
                (sum, text) -> sum + text.length(),
                Integer::sum
        );
// totalLength = 6
```

`accumulator` adds the element's length to a partial result; `combiner` merges partial sums. They must be consistent with the identity and associative behavior. Do not omit `combiner` or use it for a different operation from the accumulator.

## 12. Collectors, Grouping, and Concurrent Reductions

### 12.1. `groupingBy` Without a Manually Shared Map

```java
List<String> words = Arrays.asList(
        "ant", "ape", "bear", "bee", "boat");

Map<Character, List<String>> grouped = words.parallelStream()
        .collect(Collectors.groupingBy(s -> s.charAt(0)));
```

`groupingBy` can create intermediate results and merge them during parallel execution. You do not need to create a shared `HashMap` and add elements inside `forEach`. Iteration order of the resulting `Map` is not guaranteed to match key encounter order unless the Map implementation promises it; sort keys when presenting output.

### 12.2. `groupingByConcurrent` When Semantics Allow

```java
ConcurrentMap<Character, List<String>> grouped =
        words.parallelStream()
                .unordered()
                .collect(Collectors.groupingByConcurrent(
                        s -> s.charAt(0)));
```

This snippet requires importing `java.util.concurrent.ConcurrentMap` or using the fully qualified name. `groupingByConcurrent` provides a concurrent, unordered collector per its contract. The order of elements in each group's list **should not be assumed to match encounter order** when the pipeline operates in parallel.

Use it only when the business result **does not require ordering** and benchmarks prove a benefit. A concurrent collector does not automatically make every task more efficient; it can still face contention or other overhead.

### 12.3. Do Not Equate "Parallel" with "Collector Running Concurrently into One Container"

A parallel stream can accumulate into multiple separate result containers and then **combine** them, even when a container like `ArrayList` is not thread-safe. Thus, `parallelStream().collect(Collectors.toList())` is valid usage; you do not need `Collections.synchronizedList` inside callbacks.

Concurrent reduction into a single shared container has specific conditions involving `Collector.Characteristics.CONCURRENT` and encounter order. Simply choosing the right collector delegates the necessary coordination logic to the Stream API.

## 13. Lazy Evaluation and When the Collection Is Modified

`Collection.stream()` and `parallelStream()` are typically **lazy**: intermediate operations do not execute when declared. With standard Collection sources that have an appropriate spliterator, modifying the source **before the terminal operation begins** can be reflected in the result.

```java
List<String> source = new ArrayList<>(
        Arrays.asList("a", "b"));

Stream<String> stream = source.stream();

source.add("c"); // Modified before terminal operation.

List<String> result = stream.collect(Collectors.toList());
// With standard ArrayList: [a, b, c]
```

This illustrates **late-binding** on a well-behaved source, not a promise that "the stream took a snapshot." Nor should you generalize that every custom Collection has the same binding as `ArrayList`.

### 13.1. Mutating the Source While a Terminal Operation Is Running Is Different

```java
List<Integer> numbers = new ArrayList<>(
        Arrays.asList(1, 2, 3, 4));

// DO NOT: mutate the source itself inside a callback.
// numbers.parallelStream()
//        .forEach(numbers::remove);
```

This is **interference** on a non-concurrent Collection. Results may be wrong or throw an exception. Using `parallelStream` does not automatically turn the source into a concurrent collection.

### 13.2. Concurrent Collections Have Different Contracts, but Are Not Exempt from Checks

Concurrent collections typically have traversal mechanisms suited to concurrent updates, but **semantics must be read per implementation**. You may observe data before or after a concurrent update depending on the collection type; "concurrent" does not make an aggregation over mutating data a consistent snapshot.

If a fixed dataset is required, design an **explicit snapshot** or synchronize access under a specific contract. If you only need high throughput over data allowed to mutate, you can choose an appropriate concurrent collection and test thoroughly.

### 13.3. Parallel Does Not Protect a Collection-Backed Stream from Updates by Other Threads

Do not share a mutable `ArrayList` between producers adding/removing elements and a `parallelStream()` pipeline traversing it without an appropriate synchronization or data-restructuring policy. **Using multiple workers does not fix source race conditions.**

## 14. `parallelStream()` and Blocking I/O

A CPU-bound computation such as pure arithmetic transformations can fit a parallel stream after measuring performance. Conversely, **blocking I/O** or calling HTTP/databases inside each callback easily creates issues:

- Work units have uneven wait times, making balanced splitting difficult.
- Shared workers can be occupied while waiting on I/O.
- Explicit concurrency limits, timeouts, retries, and backpressure policies are needed.
- When errors occur across multiple items, propagation/cancellation does not automatically become a full orchestration model.
- Side effects such as database writes do not become idempotent merely by using a Stream.

An example requiring careful consideration:

```java
// NOT A GOOD DEFAULT FOR I/O:
// urls.parallelStream()
//     .map(url -> httpClient.fetch(url))
//     .collect(Collectors.toList());
```

This snippet is conceptual; `httpClient.fetch` is a hypothetical application API, **not a defined Java SE method**. When handling large numbers of I/O requests, you should typically choose a concurrency mechanism with **appropriate resource bounds and cancellation/timeouts** instead of defaulting to `parallelStream`.

There is no need to adopt obsolete APIs for parallel processing. The goal is to choose a modern mechanism whose coordination contract fits the system, not to replace every loop with a Stream.

## 15. When to Use `stream()`, When to Consider `parallelStream()`?

**Prefer `stream()`** when:

- Data is small or per-element work is very fast.
- Processing order matters, especially with side effects.
- The pipeline has many stateful stages or high order-maintenance cost.
- The workload involves heavy I/O/blocking or depends on shared state.
- You want simple, easy-to-debug code with stable latency.
- Measurements have not yet proved parallel yields a benefit.

**Consider `parallelStream()`** when:

- The source has many elements and splits well.
- Per-element work is relatively heavy, CPU-bound, independent, and evenly splittable.
- Callbacks are stateless, non-interfering, and thread-safe by design.
- Reductions/collectors have contracts supporting result merging.
- Ordering is not strictly constrained or order-maintenance cost is acceptable.
- Spare CPU capacity exists and real benchmarks show improved throughput/latency.

**Do not use parallel as a workaround to mask bugs:** if sequential gives the right result while parallel gives random results, you usually need to fix shared mutable state, associativity, or ordering semantics — not just add more threads.

### 15.1. Benchmarking Properly

Compare timings on **realistic datasets**, ensuring at least:

1. Sequential and parallel pipelines have **the same result semantics**.
2. Data has representative size and distribution.
3. The runtime is warmed up; JIT/GC and environmental noise are accounted for.
4. Multiple measurements are taken with median/distribution statistics, not picking a single random run.
5. Latency, CPU utilization, allocation, and impact on other requests are also examined.
6. Never benchmark with `System.out.println` inside callbacks because console I/O and locking distort processing-cost ratios.
7. For complex workloads, consider a dedicated JVM benchmarking tool such as **JMH** instead of comparing two `System.nanoTime()` readings in a single run.

JMH is a popular benchmarking tool in the OpenJDK ecosystem; it is **not required** to use Streams and does not replace correctness testing.

## 16. Complete Java Program: Comparing Sequential and Parallel

Create **`CollectionStreamModesDemo.java`**. The program uses Java 8-compatible APIs, compiles/runs on JDK 17+, and **only prints deterministically ordered results**, without printing thread names or callback orders that could vary.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class CollectionStreamModesDemo {

    public static void main(String[] args) {
        List<Integer> numbers =
                Arrays.asList(5, 1, 4, 2, 3, 6);

        System.out.println("Sequential mode: "
                + numbers.stream().isParallel());
        System.out.println("Parallel mode: "
                + numbers.parallelStream().isParallel());

        List<Integer> sequential = numbers.stream()
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .collect(Collectors.toList());

        List<Integer> parallel = numbers.parallelStream()
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .collect(Collectors.toList());

        System.out.println("Sequential result: " + sequential);
        System.out.println("Parallel result: " + parallel);
        System.out.println("Equal results: "
                + sequential.equals(parallel));

        int seqSum = numbers.stream()
                .reduce(0, Integer::sum);
        int parSum = numbers.parallelStream()
                .reduce(0, Integer::sum);
        System.out.println("Sequential sum: " + seqSum);
        System.out.println("Parallel sum: " + parSum);

        boolean finalSequential = numbers.stream()
                .parallel()
                .sequential()
                .isParallel();
        System.out.println("Final sequential: " + finalSequential);

        System.out.println("Ordered output:");
        numbers.parallelStream()
                .forEachOrdered(System.out::println);

        Optional<Integer> first = numbers.parallelStream()
                .filter(n -> n > 2)
                .findFirst();
        System.out.println("First > 2: " + first.get());

        List<String> words = Arrays.asList(
                "ant", "ape", "bear", "bee", "boat");

        Map<Character, Long> counts = words.parallelStream()
                .collect(Collectors.groupingBy(
                        s -> s.charAt(0),
                        Collectors.counting()));

        System.out.println("Counts: " + new TreeMap<>(counts));

        LinkedHashSet<String> ordered = new LinkedHashSet<>();
        ordered.add("A");
        ordered.add("B");
        ordered.add("C");
        List<String> setResult = ordered.parallelStream()
                .collect(Collectors.toList());
        System.out.println("LinkedHashSet order: " + setResult);

        List<String> source = new ArrayList<>(
                Arrays.asList("x", "y"));
        java.util.stream.Stream<String> pending = source.stream();
        source.add("z");
        System.out.println("Late binding: "
                + pending.collect(Collectors.toList()));
    }
}
```

Compile and run:

```bash
javac CollectionStreamModesDemo.java
java CollectionStreamModesDemo
```

**Expected stdout per the contracts of the Collections/Streams used:**

```text
Sequential mode: false
Parallel mode: true
Sequential result: [16, 4, 36]
Parallel result: [16, 4, 36]
Equal results: true
Sequential sum: 21
Parallel sum: 21
Final sequential: false
Ordered output:
5
1
4
2
3
6
First > 2: 5
Counts: {a=2, b=3}
LinkedHashSet order: [A, B, C]
Late binding: [x, y, z]
```

**Explanation:**

1. `numbers.stream()` sets sequential mode; `numbers.parallelStream()` sets parallel mode. `isParallel()` observes the mode, not the worker count.
2. The even elements in source List `[5,1,4,2,3,6]` are `4,2,6`. After `map(n -> n*n)`, both pipelines produce `[16,4,36]` in encounter order.
3. `reduce(0,Integer::sum)` gives the same sum 21 thanks to an appropriate identity and associative operation.
4. `stream().parallel().sequential()` has sequential as its final mode, so `isParallel()` returns false.
5. `forEachOrdered` prints 5,1,4,2,3,6 in the List's encounter order even though the pipeline is in parallel mode. **Do not infer that earlier callbacks ran in the same order**.
6. `findFirst` after the filter `n > 2` returns 5 because 5 is the first element matching the condition in the List.
7. `groupingBy`/`counting` counts two words starting with `a` and three words starting with `b`; wrapping the resulting Map in a `TreeMap` when printing ensures deterministic key order.
8. `LinkedHashSet` has an encounter order matching the insertion order A,B,C; the `toList` collector on an ordered stream preserves that order.
9. The source `ArrayList` has `"z"` added before the terminal operation, and the pipeline retrieves the Collection's current elements under the appropriate late-binding rules, yielding `[x,y,z]`.

The program intentionally **does not print** thread IDs, `parallel forEach` order, `findAny` results, or execution times, because those values do not have a fixed mandatory stdout.

## 17. Practical Application Scenarios

### 17.1. Creating a Simple Summary Report

```java
List<Integer> prices = Arrays.asList(10, 20, 30);
int total = prices.stream()
        .mapToInt(Integer::intValue)
        .sum(); // 60
```

The sequential approach is clear enough and usually appropriate for small datasets.

### 17.2. Arithmetic Computation Over a Large Number of Elements

```java
long energy = largeNumbers.parallelStream()
        .mapToLong(n -> (long) n * n)
        .sum();
```

This example is an **illustrative snippet in a context where `largeNumbers` is an appropriate `Collection<Integer>`**, not a standalone runnable file. If overflow must be avoided, you must check the data range and use appropriate numeric types/algorithms; `long` does not guarantee freedom from overflow for all inputs. Choose parallel only after benchmarking.

### 17.3. Business Processing That Requires Ordering

```java
List<String> steps = Arrays.asList(
        "validate", "reserve", "charge");

// If each step has mandatory ordered side effects,
// do not use parallelStream().forEach(...).
for (String step : steps) {
    // Perform controlled business step.
}
```

A workflow with sequential state dependencies usually fits clear sequential code better than trying to parallelize and hoping order is preserved.

### 17.4. Data from a Map

```java
Map<String, Integer> quantities = new java.util.HashMap<>();
quantities.put("book", 2);
quantities.put("pen", 3);

int total = quantities.entrySet().stream()
        .mapToInt(entry -> entry.getValue())
        .sum(); // 5
```

Use `entrySet()` when you need both key and value; `values()` when you only need values. Do not call `Map.stream()` because `Map` does not implement `Collection`.

## 18. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| "`parallelStream()` is always faster" | Splitting/scheduling/combining have overhead | Benchmark the real workload |
| "Parallel always uses exactly N threads" | Implementation/scheduler does not promise thread count | Do not depend on thread count |
| "Parallel is async" | Terminal operations typically finish before returning | Use async APIs when async orchestration is needed |
| "Parallel makes List thread-safe" | Source/callbacks must still be non-interfering | Do not mutate List during traversal |
| "Using `ArrayList.add` inside parallel forEach is fine" | Causes data races | Use `collect` |
| "Map has `stream()` directly" | Map does not extend Collection | Use `entrySet`/`keySet`/`values` |
| "Ordered result means mapper runs in order" | Encounter order differs from execution order | Do not rely on callback scheduling |
| "`forEach` preserves order on a parallel List" | `forEach` does not promise encounter order | Use `forEachOrdered` when ordered side effects are needed |
| "`unordered()` always optimizes" | Depends on pipeline and source | Drop ordering only when business logic permits |
| "`findAny` is the first element" | Can pick any matching element | Use `findFirst` if the first is needed |
| "Any `reduce` can be parallelized" | Operator must be associative with proper identity | Verify the reduction contract |
| "`count()` forces `peek` to run" | Element processing may be elided | Do not put mandatory logic in `peek` |
| "Stream is a collection copy" | Stream only represents a pipeline | Use a terminal operation to materialize |
| "One Stream can run multiple terminal operations" | Stream is single-use | Create a new Stream from the Collection |
| "`HashSet` preserves order like List" | HashSet does not commit to order | Choose an ordered source or sort if needed |
| "Collector `toList()` is always a mutable ArrayList" | No specific implementation guarantee | Use `toCollection(ArrayList::new)` when needed |
| "Source concurrency protects an external counter" | Collection thread safety and callback safety differ | Avoid shared mutable state |
| "`stream()` always captures a snapshot" | Source may be late-binding | Copy data explicitly when a snapshot is needed |
| "Small data should also be parallelized" | Overhead can exceed the work | Prefer sequential |
| "Parallel is a good default for HTTP/database calls" | Blocking and shared resources need coordination | Use bounded/appropriate concurrency |

## 19. Checklist Before Choosing an Execution Mode

1. Is the source actually a `Collection<E>`? For `Map`, did you pick the right view?
2. Does the Collection have a contractual encounter order? Does that order matter to the result?
3. Does the pipeline contain only stateless/non-interfering callbacks?
4. Is there any shared mutable state or source mutation during traversal? If so, fix the design first.
5. Does the terminal operation have an associative aggregation/proper identity to parallelize?
6. Are there short-circuit/ordered `limit`/`distinct`/`sorted` stages? Could parallel costs be high?
7. Can the source be split into relatively balanced parts via `Spliterator`?
8. Is the per-element work heavy enough to offset splitting and combining costs?
9. Are there enough free CPUs without hurting other concurrent workloads?
10. Do you need an **async job**, timeouts, retries, or I/O bounds? Parallel Stream does not replace orchestration APIs.
11. Are you relying on `forEach` order or `findAny`? If so, define ordering requirements explicitly.
12. Are you using `peek`/side effects to write business data? Replace with a collector/reduction.
13. Are you targeting the right Java version? `Collection.stream/parallelStream` are from Java 8; `Stream.toList()` is Java 16+, so Java 8-compatible examples use `Collectors.toList()`.
14. Have you tested that sequential and parallel produce **the same result** on relevant inputs?
15. Have you benchmarked with warm-up, multiple runs, and representative sizes?
16. Are you creating a new Stream for each traversal instead of reusing a consumed Stream?
17. If the source is mutable, do changes happen before or **during** the terminal operation? Is the source consistency policy clear?

**Conclusion:** `Collection.stream()` is the default starting point for a **sequential** pipeline, easy to understand and efficient enough in many situations. `Collection.parallelStream()` uses the same pipeline model but requests **parallel execution mode** to potentially leverage work splitting. Neither copies the source, automatically synchronizes data, fixes shared state bugs, nor guarantees higher performance. Get the computation semantics right first, keep callbacks pure/non-interfering, understand encounter order, and test/benchmark — that is the safe and effective way to use Streams from Collections in modern Java.

## Standard References

- Java SE 25 API, **`java.util.Collection`** — definition of `stream()` and `parallelStream()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html
- Java SE 25, **`java.util.stream` package summary** — pipeline model, sequential/parallel modes, sources, non-interference, side effects, reduction: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- Java SE 25 API, **`Stream`** — intermediate/terminal operations and ordering: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Java SE 25 API, **`BaseStream`** — `isParallel()`, `parallel()`, `sequential()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html
- Java SE 25 API, **`Spliterator`** — source characteristics and splittability: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html
- OpenJDK, **JMH — Java Microbenchmark Harness** (when dedicated benchmarking is needed): https://openjdk.org/projects/code-tools/jmh/

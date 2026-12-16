# Cost of Stream Chains vs. Loops on Real-World Data

A common question when using the Java Stream API is: **"Is writing a filter/map/reduce chain slower than a for-loop?"**. The technically accurate answer is **it depends on the data, algorithm, source type, element types, JVM version, and how you measure**. A simple loop is sometimes faster and allocates less; a primitive Stream can run very close to a loop after JIT optimization; a pipeline creating many objects, sorting, or grouping can consume substantial memory; and a filter/map chain can be *fused* into a single pass without creating an intermediate list for each step.

If we rely solely on gut feelings like "functional syntax has overhead" or "Streams are optimized so they are always fast", we easily make wrong decisions. Functional programming aims for **immutable data, pure functions, composable transformations, and explicit side effects**. Those properties bring value in correctness and maintainability, yet **they do not come free of CPU, allocation, GC, and memory access costs**. Conversely, writing a fast for-loop does not mean abandoning functional thinking: an imperative algorithm can keep mutable variables **local**, leak no state to the API, and remain easy to reason about.

This lesson belongs to the **Performance and Resources** chapter in the **FUNCTIONAL_PROGRAMMING** module, focusing on a **fair comparison between Java Streams and loops** on realistic data patterns. Foundational examples use **Java 8+**; **JMH** microbenchmark examples require adding separate benchmark library dependencies and include scope notes. No hypothetical benchmark numbers are presented as real measured results.

## Learning Objectives

After this lesson, you can:

1. Describe the cost model of a Stream pipeline: source reading, callbacks, boxing/unboxing, intermediate state, terminal operations, and memory locality.
2. Compare **two semantically equivalent algorithms** instead of accidentally comparing two pieces of code doing different work.
3. Distinguish **Stream<T>**, **IntStream/LongStream/DoubleStream**, map, mapToLong, boxed, collect, and reduce.
4. Explain **lazy evaluation, operation fusion, short-circuiting**, and when sorted, distinct, or groupingBy forces the system to hold state.
5. Analyze how **primitive arrays, ArrayList, LinkedList, object data, memory regions, cache, and GC** affect measurements.
6. Understand why **parallelStream()** has task-splitting and result-merging costs, and is not faster by default.
7. Design benchmarks with **JMH**, avoiding dead-code elimination, missing warm-up, unrepresentative data, and bundled I/O.
8. Choose Streams, loops, or a hybrid approach based on **real data, correctness, readability, and measurable performance goals**.

## 1. Ask the Right Questions Before Comparing

Instead of asking "Is Stream or for faster?", clarify:

- What is the **source data**: int[], ArrayList<Integer>, list of Orders, LinkedList, large file, database cursor, or infinite stream?
- What is the **size**: 20 elements, 50,000, 10 million, or unbounded streaming data?
- What is the **task**: summing, finding the first match, grouping by key, sorting, deduplicating, building a collection, or calling APIs?
- What does the **output** require: preserving order, floating-point precision, removing duplicates, or allowing short-circuiting?
- What is the **target metric**: p95/p99 latency, throughput, allocated bytes, CPU, peak memory, GC, or energy?
- What is the **environment**: JDK version, CPU, heap, GC, JIT, concurrent load, worker count?
- Is there an **opportunity to change the algorithm**? Going from O(n²) to O(n log n) usually matters more than changing `for` syntax to `stream`.

### 1.1. Only Compare Speed When Both Pieces Do the Same Work

~~~java
import java.util.List;

static long sumPositiveLoop(List<Integer> numbers) {
    long sum = 0L;
    for (Integer value : numbers) {
        if (value > 0) {
            sum += value.longValue();
        }
    }
    return sum;
}

static long sumPositiveStream(List<Integer> numbers) {
    return numbers.stream()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

Both functions select positive elements and sum them into a `long` result, assuming non-null elements. This comparison **makes more sense** than having a loop only compute a sum while the Stream sorts, collects to a list, and sums.

Even the comparison above must consider **overflow**: `long` can overflow if sums are huge. If the business requires overflow detection, **both versions** must follow a consistent policy, such as `Math.addExact`, rather than one silently wrapping around.

### 1.2. Read Performance Reports Like Experiment Reports

A useful conclusion generally takes the form:

> On **JDK X, CPU Y, int[] source of size N, filter selecting p% of elements, task purely summing numbers**, version A has measured latency/throughput/allocation metrics with dispersion bounds; on other inputs, re-measure.

A statement like **"Streams are 5x slower than for-loops"** without workload, JDK, measurement method, code versions, warm-up, and error margins **is insufficient for decision-making**. Benchmarks are valuable when answering a concrete engineering question, not when turned into style debates.

## 2. Cost Model: Algorithm First, API Second

Roughly conceptualized:

~~~text
Execution time
≈ reading source data
 + per-element processing
 + traversal/dispatch/callback overhead
 + allocation + GC
 + intermediate state/sorting/hashing
 + task splitting/merging if parallel
 + I/O if any
~~~

This is a **qualitative model**, not a strictly independent additive formula: CPU caches, branch prediction, JIT, allocation, and GC interact. What matters is **finding what dominates** the problem.

### 2.1. Algorithmic Complexity Usually Dominates Syntax Cost

| Need | Common Approach | Reference Time Cost |
| --- | --- | --- |
| Sum | For or Stream sum | O(n) |
| Find matching element | For with break / findFirst | O(n) worst case, can stop early |
| Filter and build list | For+add / filter+collect | O(n) + storing results |
| Sort | Sort | O(n log n) in standard comparison model |
| Distinct by hash | HashSet / distinct | Typically expected O(n), hash-dependent |
| Group by key | HashMap / groupingBy | Typically expected O(n), with hash and group costs |
| Check every element against every element | Nested loops / nested streams | O(n²) without algorithmic improvement |

If an algorithm traverses n elements linearly, changing `for` to `map/filter` usually **does not change big-O**. Yet if `sorted` is used, switching syntax to a plain `for` will not magically make sorting cheap; you must re-examine **whether the problem requires sorting**.

### 2.2. Constant Factors Can Matter When Operations Are Very Light

For a pipeline merely summing 20 integers, creating the pipeline, lambdas/spliterators/dispatch can make up a significant fraction. For 20 million records where each must parse JSON or perform cryptography, Stream traversal overhead may become tiny compared to the main work.

**There is no universal threshold N** above which Streams definitely win or lose. The threshold depends on JVM, hardware, element types, and work per element.

### 2.3. Time Cost Differs from Resource Cost

Two approaches with similar latency can still differ in:

- **Allocated bytes/op**: how many new object bytes are created per operation.
- **GC frequency/pause**: whether intermediate objects cause more collections.
- **Peak live memory**: how much data must stay alive simultaneously.
- **CPU usage**: using one core or many cores; if more, are resources left for other requests?
- **Cache locality**: reading contiguous memory versus chasing scattered objects.

An optimization that lowers single-request latency by using many cores can **reduce overall system throughput** if the server handles many concurrent requests.

## 3. A Stream Pipeline Does Not Create a List After Every Step

A common but false belief: every `filter` and `map` automatically creates an intermediate list, and the next step traverses that list.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> normalized = names.stream()
    .filter(name -> name != null)
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

With **stateless intermediate operations** such as `map` and `filter`, Stream pipelines usually operate **lazily** and can **fuse** processing: an element passes through steps to the terminal operation, rather than materializing a List at every step.

~~~text
Element A:
  filter -> map -> filter -> map -> collector
Element B:
  filter -> map -> filter -> map -> collector
...
~~~

That **does not mean zero allocation**. In the example, `trim()` or `toUpperCase()` may create new Strings depending on content/JDK; `collect` needs a result container; the lambda pipeline also has initialization/dispatch costs depending on optimizations. Still, saying "4 Stream steps mean 4 intermediate lists" is inaccurate for the pipeline above.

### 3.1. Laziness Means No Work Until a Terminal Operation

~~~java
java.util.stream.Stream<Integer> pipeline =
    java.util.stream.Stream.of(1, 2, 3)
        .map(n -> n * 2);

// No terminal operation yet: map does not have to produce three results yet.
long count = pipeline.count();
~~~

In Java 8, the pipeline is usually evaluated when the terminal operation is called; from later JDKs onward, optimizations allow `count` to skip executing `map` if the size can be inferred. Never put mandatory side effects in `map` expecting `count` to always run the callback; "lazy" does not mean "exactly once per element".

### 3.2. Intentional Materialization Actually Carries a Cost

~~~java
List<String> intermediate = names.stream()
    .filter(name -> name.startsWith("A"))
    .collect(Collectors.toList());

List<String> result = intermediate.stream()
    .map(String::toLowerCase)
    .collect(Collectors.toList());
~~~

Here there are **two terminal `collect`s**, actually creating an intermediate List. If `intermediate` does not need to be reused, they can be combined into one pipeline:

~~~java
List<String> result = names.stream()
    .filter(name -> name.startsWith("A"))
    .map(String::toLowerCase)
    .collect(Collectors.toList());
~~~

Yet if `intermediate` is used for multiple purposes, caching it **can reduce repeated computation**. There is no rule "never materialize"; examine the data and goals.

### 3.3. Splitting into Multiple Pipelines Can Traverse the Source Repeatedly

~~~java
long eligibleCount = orders.stream()
    .filter(Order::isEligible)
    .count();

long totalMinor = orders.stream()
    .filter(Order::isEligible)
    .mapToLong(Order::getAmountMinor)
    .sum();
~~~

If `isEligible` is expensive or the list is huge, this can mean **two traversals**. Both can be combined in **one loop** or **one collector aggregating both metrics**, though a custom stateful collector/combiner must be designed properly, especially if run in parallel.

In the snippet above, `Order` is an assumed domain type with the described methods, not a class declared in the code block.

## 4. Loops and Streams Can Have Different Runtime Costs

### 4.1. Simple Loop Over a Primitive Array

~~~java
static long sumPositiveLoop(int[] numbers) {
    long sum = 0L;
    for (int value : numbers) {
        if (value > 0) {
            sum += value;
        }
    }
    return sum;
}
~~~

Memory access and loop control are very direct: read `int` from array, check condition, add to `long`. The JVM can optimize the loop using strategies like inlining, range-check elimination, or vectorization in some situations; do not claim every loop is SIMD-vectorized.

### 4.2. Primitive IntStream

~~~java
import java.util.Arrays;

static long sumPositivePrimitiveStream(int[] numbers) {
    return Arrays.stream(numbers)
        .filter(value -> value > 0)
        .asLongStream()
        .sum();
}
~~~

`Arrays.stream(int[])` returns **`IntStream`**, not `Stream<Integer>`. `filter` operates on primitive `int` values; `asLongStream` converts to `long` without creating an `Integer` per element.

### 4.3. Boxed Stream

~~~java
import java.util.Arrays;

static long sumPositiveBoxedStream(int[] numbers) {
    return Arrays.stream(numbers)
        .boxed()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

`boxed()` brings `int` values into an **`Integer` object** context. This can create allocation pressure and increase indirection, though the JIT sometimes eliminates some objects via escape analysis. Do not assert **there is always exactly one `Integer` allocation per element**: `Integer` caching and JVM optimizations can change that. What is certain is that **the reference-type path carries overhead risks absent in primitive `IntStream`**.

### 4.4. Comparison Table for a Sum Operation

| Path | Intermediate Data | Potential Costs | Advantage |
| --- | --- | --- | --- |
| For-each over int[] | int, long | Branch/loop, array access | Simple, easy to optimize, no boxing |
| Arrays.stream(array).filter(...).asLongStream().sum() | Primitive stream | Pipeline/spliterator/callback | Clear filter/aggregate expression, no per-int boxing |
| Arrays.stream(array).boxed().filter(...).mapToLong(...).sum() | Integer in the middle | Boxing, objects/GC, extra type step | Useful when generic API is required |
| List<Integer>.stream().mapToLong(...).sum() | Integer already in List | Reference read + unbox | Fits when source is already List<Integer> |

Do not compare an **`int[]` array** version against a **`List<Integer>` created inside the benchmark** and conclude the overhead is solely due to Stream. Changing the source type changes **data structure and preparation cost**, not just the traversal API.

### 4.5. Does a Lambda Create an Object on Every Call?

~~~java
int threshold = 100;
long count = Arrays.stream(numbers)
    .filter(n -> n >= threshold)
    .count();
~~~

A non-capturing lambda and a capturing lambda may be implemented/instantiated differently. The JVM has optimizations such as inlining or reusing function objects; **you cannot infer from arrow syntax how many objects are actually allocated**. Measure allocations with a profiler/JMH instead of guessing.

## 5. Short-Circuiting and Selectivity Determine Actual Work

**Lazy evaluation** and **short-circuiting** allow both loops and Streams to avoid traversing the entire source. However, **where operators are placed** and **how inputs are distributed** strongly affect how many callbacks actually run.

### 5.1. Finding the First Match: break and findFirst

~~~java
import java.util.List;
import java.util.Optional;

static String findFirstMatchLoop(List<String> names) {
    for (String name : names) {
        if (name.startsWith("VIP-")) {
            return name;
        }
    }
    return null; // Specific convention of the loop version.
}

static Optional<String> findFirstMatchStream(List<String> names) {
    return names.stream()
        .filter(name -> name.startsWith("VIP-"))
        .findFirst();
}
~~~

The two APIs return **different representations when not found** (`null` vs. `Optional.empty`), yet express the same business semantics. When benchmarking, normalize outputs or compare converted results to avoid uneven work.

With 1 million records:

- If the first record matches, both **can stop very early**.
- If no record matches, both **typically inspect everything**.
- If the match sits near the end of the source, the short-circuit benefit may be small.

Not just **N**, but **data distribution and match position** determine cost.

### 5.2. anyMatch, allMatch, noneMatch, and limit

~~~java
boolean hasNegative = java.util.Arrays.stream(numbers)
    .anyMatch(n -> n < 0);

long firstTenPositive = java.util.Arrays.stream(numbers)
    .filter(n -> n > 0)
    .limit(10)
    .asLongStream()
    .sum();
~~~

`anyMatch` can stop upon finding a negative element. The second pipeline computes **the sum of up to the first ten positive numbers**, not the sum of the first ten source elements. If the data has very few positive numbers, many elements must still be read before reaching the limit.

**Do not reorder `filter` and `limit` arbitrarily**:

~~~java
// A: take up to the first 10 positive numbers.
Arrays.stream(numbers).filter(n -> n > 0).limit(10);

// B: inspect only the first 10 source numbers, then drop non-positive ones.
Arrays.stream(numbers).limit(10).filter(n -> n > 0);
~~~

The two pipelines have **different semantics**, so do not benchmark their speeds as if they were the same algorithm.

### 5.3. Ordering Filters and Expensive Transformations

Suppose computing a risk score for an `Order` is CPU-intensive. If a preliminary condition is cheap and filters out many orders:

~~~java
long risky = orders.stream()
    .filter(order -> order.isActive())
    .mapToLong(order -> expensiveRiskScore(order))
    .filter(score -> score > 1000L)
    .count();
~~~

The code above assumes `Order` and `expensiveRiskScore` belong to the application. When many Orders are inactive, filtering first avoids many score calculations. Yet if a filter must execute after scoring due to logical dependencies, you cannot simply swap positions for performance.

**Selectivity** is a parameter to record in benchmarks: whether 1%, 50%, or 99% of elements pass a condition often produces very different runtime behavior.

### 5.4. Short-Circuiting Has Special Behavior in Parallel

In `parallelStream`, multiple partitions may be processing before a stop signal propagates. With `findFirst` on an encounter-ordered source, the runtime must also guarantee "first in source order"; that can be more expensive than `findAny` when order does not matter.

Do not infer from a correct result that **the predicate runs exactly up to the matched element's position** in parallel execution. In particular, never place logic that must run once per element inside a predicate.

## 6. Stateful Operators: Where Memory and Sorting Costs Appear

A pipeline might not allocate a list per `map`, yet some operators must remember data to return correct results. **`sorted`**, **`distinct`**, **`skip/limit`** in some ordered parallel contexts, and grouping collectors are key points to analyze.

### 6.1. sorted: Full Sorting Can Dominate

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> sorted = names.stream()
    .map(String::trim)
    .sorted()
    .collect(Collectors.toList());
~~~

On a finite source of n elements, sorting typically costs **O(n log n)** comparisons (under standard assumptions) and requires state to hold elements for sorting. Stream overhead may be a small fraction compared to **long string comparisons, allocations, and sorting**.

If the business only needs **the smallest element**, sorting everything and taking the first element is usually wasteful:

~~~java
java.util.Optional<String> smallest = names.stream()
    .min(String::compareTo);
~~~

`min` computes an aggregate value without maintaining a sorted list; the algorithmic difference is the big optimization.

### 6.2. distinct: Must Track Seen Values

~~~java
List<String> unique = names.stream()
    .distinct()
    .collect(Collectors.toList());
~~~

`distinct` typically needs a structure remembering seen elements; when n values are mostly distinct, memory for `distinct` state can grow with element count. Object `equals`/`hashCode` comparisons also carry cost. If keys are normalized and you only need to know **whether duplicates exist**, a `Set` or specialized check may avoid building a distinct List.

With **parallel streams having encounter order**, `distinct` must preserve stability relative to input order when required, which can introduce barriers and notable cost. If result order does not matter, **`unordered()`** can unlock optimizations, but only when the domain permits dropping the ordering constraint.

### 6.3. groupingBy: Many Objects, Many Keys, and Merge Costs

~~~java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<String, Long> counts = events.stream()
    .collect(Collectors.groupingBy(
        Event::getCategory,
        Collectors.counting()
    ));
~~~

Assumes `Event` is a domain type with `getCategory`. The result creates a Map, key storage, counts, and associated objects. Cost depends on:

- **Element count** and **distinct group count**.
- Cost of computing `hashCode`, `equals`, and key allocation if the classifier creates new keys.
- Cost of **merging multiple Maps** if using parallel `groupingBy`.
- How long the result state must live and whether it is freed promptly.

**`groupingByConcurrent`** can change concurrency/ordering characteristics, yet is not faster by default, especially when there are **few keys and concentrated contention**.

### 6.4. Table for Identifying Intermediate State

| Pipeline | Intermediate State Potentially Needed | Main Warning |
| --- | --- | --- |
| stateless map/filter + sum | Running sum, pipeline | Callbacks and primitive/boxing |
| filter + collect(toList) | Result list | Retained element count and capacity |
| sorted + collect | Sort storage and result list | O(n log n), peak memory |
| distinct + count | Duplicate-tracking state | Hash/equality, number of unique values |
| groupingBy + counting | Map by key and counters | Many groups, merge/map allocation |
| joining | Result string buffer | Output length, buffer resizing |
| limit on ordered parallel | Position/ordering dependent | Branch coordination, early cutoff |

### 6.5. Difference Between Streaming Computation and Loading All Data

If data comes from a **file, socket, cursor, or API**, cost can be dominated by I/O. Running a stream over a collection **already loaded into RAM** and processing a file **line by line** are two different problems.

A line-by-line file pipeline can avoid loading the whole file, yet file streams must **close resources**; for example using `try-with-resources`:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countWarnings(Path path) throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> line.contains("WARN")).count();
    }
}
~~~

When measuring, separate **file read/decode time** from **filter/count time**, and do not compare against a loop over RAM-cached data as if the two cases were equivalent.

## 7. Data Structures and Locality Often Matter More Than Syntax

### 7.1. int[] and List<Integer> Are Two Different Memory Layouts

An **`int[]`** array stores `int` values contiguously in a single array block. An **`ArrayList<Integer>`** stores an array of **references** pointing to `Integer` objects (some `Integer`s may be shared/cached). Accessing data from an object list can cause **indirection** and poorer locality, even if elements were pre-allocated before the benchmark.

~~~text
int[]:
[11][22][33][44]  (primitive values)

ArrayList<Integer>:
[ref1][ref2][ref3][ref4] -> Integer objects
~~~

Therefore, a **`Stream<int>` vs `for<int>`** study cannot be directly extrapolated to **`Stream<Order>` vs `for<Order>`**. When `Order` records are large objects, field access cost, cache behavior, and memory may dominate over Stream cost.

### 7.2. ArrayList and LinkedList

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

List<Integer> arrayList = new ArrayList<>();
List<Integer> linkedList = new LinkedList<>();
~~~

`ArrayList` typically has O(1) indexed access; `LinkedList` must walk nodes, making `get(i)` typically O(n). A poorly written loop like:

~~~java
for (int i = 0; i < linkedList.size(); i++) {
    Integer value = linkedList.get(i);
    // Process.
}
~~~

can become **O(n²)** on `LinkedList`. Versions using **for-each/Iterator** or **`stream()`** traverse linearly and avoid this issue. Concluding "Stream is faster than for" from such an experiment is really saying "linear traversal beats repeated indexed lookup on LinkedList".

### 7.3. Source Splittability When Running in Parallel

Streams use **`Spliterator`** to traverse and split data. Array/`ArrayList` spliterators usually split nicely by range, whereas sources hard to split or with special traversal costs can reduce parallel gains. Java does not promise all sources and all Spliterators have identical performance.

### 7.4. Changing Object Layout to Optimize Is Not Free

Turning an entire domain model into primitive arrays can save object overhead but hurts readability and type safety. A reasonable design sometimes uses **immutable value objects at the API** while processing **local primitive buffers** inside CPU hotspots, then constructing domain results at the boundary. This remains compatible with FP thinking: no mutable state leaks outside its owned scope.

### 7.5. Value Distribution Governs Branches and Cache

Given the same one-million-element array:

- All-negative data makes predicate **`value > 0`** always false.
- All-positive data makes the predicate always true.
- Random data near 50/50 makes the branch less predictable.

Branch prediction and the number of executed additions change. For valid benchmarks, **test multiple ratios and production-like distributions**, rather than filling all elements with one value.

## 8. Allocation and GC: Count Live Objects, Not Just Lambdas

### 8.1. Common Allocation Sources

A collection pipeline can allocate because of:

1. **Output containers** such as ArrayList, HashMap, Set, or StringBuilder.
2. **New objects inside map**, e.g. creating a DTO per element.
3. **Boxing** from int/long/double to wrappers.
4. **State data** for `distinct`, `sorted`, or `groupingBy`.
5. **Partitions/combiners** during parallel execution.
6. **Source data** built beforehand or during processing.

Each category must be separated during profiler analysis. For example, `Stream<Order>` with `map(Order::toDto)` and `collect(toList)` creates output DTOs if `toDto` allocates new objects: a for-loop returning **the same list of DTOs** must also create those DTOs. Do not attribute the entire DTO cost to "Stream-specific overhead".

### 8.2. Fair Comparison When Building a Result List

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

static List<Integer> evenLoop(List<Integer> source) {
    List<Integer> result = new ArrayList<>();
    for (Integer value : source) {
        if (value % 2 == 0) {
            result.add(value);
        }
    }
    return result;
}

static List<Integer> evenStream(List<Integer> source) {
    return source.stream()
        .filter(value -> value % 2 == 0)
        .collect(Collectors.toList());
}
~~~

Both require a list holding selected elements. The standard collector does not guarantee the exact class, mutability, or thread safety of the returned List; whereas the loop version exposes `ArrayList`. If business logic depends on those properties, choose clear result APIs/contracts before benchmarking.

### 8.3. Pre-Sizing Can Save Capacity Expansions

~~~java
List<Integer> result = new ArrayList<>(source.size());
for (Integer value : source) {
    if (value % 2 == 0) {
        result.add(value);
    }
}
~~~

Pre-sizing to `source.size()` can reduce internal array resizing costs, **but increases reserved memory** if very few elements are selected. With a one-million-element source and 1% selectivity, capacity one million can be wasteful. Compare on representative cases; defaulting to max pre-size is not always best.

### 8.4. Immutability Does Not Force Creating an Object on Every Loop Iteration

~~~java
static long totalMinorUnits(List<Long> amounts) {
    long sum = 0L; // Local mutable variable, never shared.
    for (Long amount : amounts) {
        sum = Math.addExact(sum, amount);
    }
    return sum;
}
~~~

`sum` mutates **inside the function**, yet the function can remain **observationally pure** if it depends only on unchanged inputs, does not mutate the source, has no I/O, and all errors are deterministic. FP does not ban all local mutable variables in implementations; the focus is **an external contract free of side effects**.

### 8.5. Peak Memory Differs from Total Allocated Bytes

A streaming pipeline may allocate many short-lived objects while keeping **very few objects alive simultaneously**. Conversely, a `sorted` step may keep millions of elements until sorting completes. GC and peak memory depend on **lifetimes** and reference graphs, not just new allocation counts.

For heap-constrained workloads, look at:

- **Throughput** when GC runs frequently.
- **Allocation rate**, object lifetimes, and intermediate copy count.
- **Peak retained heap** when processing large batches.
- **Latency outliers** for requests hitting pauses or contention.

JMH can measure allocation with its GC profiler in properly configured environments; production profilers/JFR offer another view. Do not deduce object size from a specific syntax without considering JVM layout.

## 9. Parallelism: Splitting Tasks Has Cost, Merging Results Also Has Cost

**`parallelStream()`** is a tool allowing some traversals/collections to utilize multiple execution threads. It is not automatically an appropriate optimization for every size and every source.

### 9.1. Qualitative Cost Model

~~~text
Sequential:
  read N elements + compute + write result

Parallel:
  create/split tasks
  + compute across partitions
  + coordinate and merge
  + handle ordering/synchronization if needed
~~~

If **computation is very light**, split/merge costs can dominate. If each element is CPU-heavy and elements are independent, parallelism can help when sufficient CPU cores and memory are available.

### 9.2. Example of the Same Sum Across Modes

~~~java
import java.util.Arrays;

static long sequential(int[] data) {
    return Arrays.stream(data).asLongStream().sum();
}

static long parallel(int[] data) {
    return Arrays.stream(data)
        .parallel()
        .asLongStream()
        .sum();
}
~~~

Both use the same `int[]` source and sum integers widened to `long`. Enabling parallel can add task/combiner overhead. For small arrays, it is usually not worth it; even for large arrays, it is not guaranteed to win if limited by memory bandwidth.

### 9.3. Memory Bandwidth Can Be the Bottleneck

A linear summation performs very little computation relative to bytes read. Once several cores scan the array together, **memory bandwidth** can saturate. Adding more cores then cannot move data from RAM to CPU proportionally faster. Hence, speedup rarely scales linearly without bound with thread count.

### 9.4. Parallel Grouping May Need to Merge Multiple Maps

~~~java
Map<String, Long> perCategory = records.parallelStream()
    .collect(Collectors.groupingBy(
        Record::getCategory,
        Collectors.counting()
    ));
~~~

The example assumes a domain `Record` with `getCategory`. Each partition may accumulate its own Map and then merge; merge cost can be large if there are many keys. **`groupingByConcurrent`** reduces or alters merging in some cases, yet can suffer contention if many elements land on few keys.

### 9.5. Algebraic Correctness Is Required for Valid Merging

Parallel reduction requires identity, associativity, and a combiner compatible with the accumulator. Standard integer addition has identity 0 and is associative within appropriate bounds; however, **subtraction is not associative**:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

If business logic needs a **specific accumulation order**, you cannot arbitrarily replace a sequential loop with parallel `reduce`. With floating-point numbers, addition can give bitwise-different results depending on grouping due to rounding; a precision policy must be set.

### 9.6. Do Not Use Shared Side Effects as an Accumulator

~~~java
long[] shared = {0L};

// Wrong in parallelStream due to race:
// Arrays.stream(numbers).parallel().forEach(n -> shared[0] += n);
~~~

Use `asLongStream().sum()` or a contract-compliant reduction instead. **`AtomicLong`** makes updates atomic yet still incurs contention and stateful callbacks; it does not turn this approach into a better option than local reduction.

### 9.7. Running Blocking I/O in Parallel Is a Separate Decision

If a mapper makes HTTP or database calls, `parallelStream` uses a task pool that does not automatically provide appropriate **timeouts, cancellation, rate limits, or bulkheads**. A dedicated executor, async client, and concurrency cap can be easier to control. Switching from `stream()` to `parallel()` without examining downstream I/O can exhaust connection pools.

### 9.8. Measure the Whole System, Not Just One Isolated Task

A single request using all cores may finish sooner, yet if the server handles hundreds of requests, total CPU/GC/context switching can rise and p99 can worsen. Decisions to enable parallel must be measured **under representative concurrency**, not just one task running alone.

## 10. JIT, Inlining, and Runtime Optimization: Do Not Measure Cold Code

The JVM does not execute Java identically from the first call to the millionth call. **Interpreter, profiling, JIT compilation, inlining, escape analysis, and GC** make microbenchmark results depend on execution history.

### 10.1. Warm-Up Matters

A benchmark run once with `System.nanoTime` may measure class loading, JIT compilation, data initialization, and incidental delays. Subsequent runs can differ. Warm up both alternatives repeatedly using a consistent procedure.

### 10.2. Inlining Can Reduce Callback Overhead

If a simple callback is inlined by the JIT, function call boundaries can be heavily optimized. However, complex polymorphic cases, unstable callbacks, or large code may optimize less well. Never say **"Stream callbacks are always expensive virtual calls"** or **"JIT always turns Streams into optimal for-loops"**: both are overgeneralizations.

### 10.3. Escape Analysis Has Limits

The JVM sometimes eliminates allocations for objects that do not escape the analysis region. Yet there is no guarantee the JVM always removes wrappers or Stream containers; when objects are stored in a result List, cross complex interfaces, or escape a method, optimization opportunities change.

### 10.4. Same Source Code, Different JDK Versions Can Differ in Performance

Runtimes, compilers, API optimizations, default GCs, and collector implementations have changed across JDKs. Benchmarks on Java 8 do not prove results on Java 17, 21, or production runtimes. **Document JDK vendor, version, and flags** when measuring.

### 10.5. JIT Can Eliminate Unused Computation Results

~~~java
// Benchmarks without a result consumer may be over-optimized:
// for (...) { calculate(); } // Result unused.
~~~

If work has no observable side effects and its result is discarded, the compiler may legally eliminate part of the computation. That does not reflect real request cost where a result must be returned. Use **JMH** with a benchmark method returning a value or `Blackhole` so the result is consumed.

## 11. Designing Microbenchmarks with JMH

**JMH (Java Microbenchmark Harness)** is a dedicated tool for small JVM measurements. It manages **warm-up, measurement, forks, state setup, result consumption, and statistics**, reducing mistakes from ad-hoc timing loops.

### 11.1. What to Compare

A useful test suite for this lesson includes four versions **all filtering positive numbers and summing to `long`**:

1. **For-loop** traversing `int[]`.
2. **`IntStream`** with `filter`, `asLongStream`, and `sum`.
3. **Boxed `Stream<Integer>`** with `boxed`, `filter`, `mapToLong`, and `sum`.
4. **Parallel `IntStream`** with the same predicate and sum.

To highlight data effects, vary **N** (array size) and **selected element percentage**, while keeping **input contents identical** across all four approaches for a given case.

### 11.2. JMH Sample Code

The snippet below uses JMH APIs; it **cannot compile with only the JDK without adding JMH dependencies and annotation processing or a JMH template project**. Place it in **`StreamVsLoopBenchmark.java`** within a properly configured JMH project.

~~~java
import java.util.Arrays;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class StreamVsLoopBenchmark {
    @Param({"100", "10000", "1000000"})
    public int size;

    @Param({"10", "50", "90"})
    public int percentPositive;

    private int[] values;

    @Setup(Level.Trial)
    public void setUp() {
        Random random = new Random(123456789L);
        values = new int[size];
        for (int i = 0; i < size; i++) {
            // Avoid 0: control expected positive percentage.
            int magnitude = random.nextInt(10000) + 1;
            boolean positive =
                random.nextInt(100) < percentPositive;
            values[i] = positive ? magnitude : -magnitude;
        }
    }

    @Benchmark
    public long loop() {
        long result = 0L;
        for (int value : values) {
            if (value > 0) {
                result += value;
            }
        }
        return result;
    }

    @Benchmark
    public long primitiveStream() {
        return Arrays.stream(values)
            .filter(n -> n > 0)
            .asLongStream()
            .sum();
    }

    @Benchmark
    public long boxedStream() {
        return Arrays.stream(values)
            .boxed()
            .filter(n -> n > 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    @Benchmark
    public long parallelStream() {
        return Arrays.stream(values)
            .parallel()
            .filter(n -> n > 0)
            .asLongStream()
            .sum();
    }
}
~~~

The methods **return `long`** so JMH consumes results per harness rules, avoiding computations whose output is discarded. **Setup** creates the same seeded distribution for each parameter and is excluded from processing measurement; the data object is created once per trial of each worker state.

### 11.3. Things to Understand Before Running

- **`@State(Scope.Thread)`**: each benchmark worker has its own state; for single-thread trials, avoids concurrent modification of data sources.
- **`@Param`**: creates multiple size/ratio cases; here there are **3 × 3 = 9** data configurations per method.
- **`@Warmup`**: gives the JVM a chance to profile/JIT before measurement.
- **`@Measurement`**: collects multiple runs; statistics show dispersion.
- **`@Fork`**: launches fresh JVM processes to reduce cross-run interference.
- **`@BenchmarkMode(AverageTime)`**: measures average time per operation, not real request p99.
- **`@OutputTimeUnit`**: changes display unit without altering test semantics.

Even with `@State(Scope.Thread)`, **`parallelStream` can still use the common pool** and is not completely isolated from other system threads/tasks. Run on a quiet machine, control CPU quotas, and evaluate concurrent load separately.

### 11.4. Do Not Confuse Average Time with Whole-System Speed

JMH `AverageTime` of an array traversal answers a relatively narrow question. It does not measure:

- **p99 latency** under real API server load.
- Impact on sibling services sharing CPU/heap.
- Network/database read and JSON serialization costs.
- Long-term memory retained after completion.
- Production cache warming versus a fixed benchmark dataset.

For production evaluation, combine **controlled microbenchmarks** with **integration/load tests** on representative data.

### 11.5. JMH and Profilers for Allocation

In an appropriate JMH configuration, the GC profiler can provide bytes allocated per operation and related metrics. Use that data to test the hypothesis that `boxedStream` creates overhead; do not predict exact bytes/op from method names beforehand.

When reporting results, record **JDK, JVM flags, CPU, heap, GC, parameter sizes, selectivity ratios, fork count, warm-up, and sample counts**, because without them others cannot reproduce the work. A win is meaningful only when larger than measurement variance or verified across reliable runs.

### 11.6. JMH Is Not a License to Use Unrealistic Dummy Data

The example above uses a random seed to **reproduce a distribution**, not claiming that distribution represents revenue or events of a specific system. For real-world relevance, include datasets with:

- Sizes across real percentiles (p50/p95/p99).
- Realistic group counts/key duplication.
- Short/long strings, valid nulls, skewed data.
- Positions where elements satisfy short-circuit conditions.
- Real source structures: arrays, ArrayList, LinkedList, database batches.

Do not run benchmarks using **sensitive production data** outside authorized environments; use synthetic data generated to non-identifying statistics.

## 12. Complete Java 8 Program: Checking Equivalence Before Measuring

The purpose of the program below is **verifying that four implementations return the same result**, not benchmarking. It uses inputs with **positive, negative, 0, and values outside common Integer caches**, helping catch discrepancies when changing pipelines.

Put the code into **`StreamCostCorrectnessDemo.java`**. This is a standalone program requiring only Java 8.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.OptionalInt;
import java.util.stream.Collectors;

public final class StreamCostCorrectnessDemo {
    static long sumPositiveLoop(int[] data) {
        long total = 0L;
        for (int value : data) {
            if (value > 0) {
                total += value;
            }
        }
        return total;
    }

    static long sumPositivePrimitive(int[] data) {
        return Arrays.stream(data)
            .filter(value -> value > 0)
            .asLongStream()
            .sum();
    }

    static long sumPositiveBoxed(int[] data) {
        return Arrays.stream(data)
            .boxed()
            .filter(value -> value > 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    static long sumPositiveParallel(int[] data) {
        return Arrays.stream(data)
            .parallel()
            .filter(value -> value > 0)
            .asLongStream()
            .sum();
    }

    static void verifySums(int[] data) {
        long expected = sumPositiveLoop(data);
        long primitive = sumPositivePrimitive(data);
        long boxed = sumPositiveBoxed(data);
        long parallel = sumPositiveParallel(data);

        if (expected != primitive ||
            expected != boxed ||
            expected != parallel) {
            throw new AssertionError(
                "Results differ: " + Arrays.toString(data)
            );
        }
    }

    static List<Integer> selectEvenLoop(List<Integer> values) {
        List<Integer> result = new ArrayList<>();
        for (Integer value : values) {
            if (value % 2 == 0) {
                result.add(value);
            }
        }
        return result;
    }

    static List<Integer> selectEvenStream(List<Integer> values) {
        return values.stream()
            .filter(value -> value % 2 == 0)
            .collect(Collectors.toList());
    }

    static OptionalInt firstNegative(int[] data) {
        return Arrays.stream(data)
            .filter(value -> value < 0)
            .findFirst();
    }

    public static void main(String[] args) {
        verifySums(new int[0]); // Empty input.
        verifySums(new int[] {0});
        verifySums(new int[] {7, -5, 0, 1500, 42});
        verifySums(new int[] {-1, -2, -3});
        verifySums(new int[] {1, 2, 3, 4, 5});
        verifySums(new int[] {
            Integer.MAX_VALUE, Integer.MAX_VALUE
        });

        List<Integer> values = Arrays.asList(
            7, 2, 0, -4, 9, 1500, 2
        );

        List<Integer> loop = selectEvenLoop(values);
        List<Integer> stream = selectEvenStream(values);

        if (!loop.equals(stream)) {
            throw new AssertionError("Filters are not equivalent");
        }

        OptionalInt negative = firstNegative(
            new int[] {8, 3, -4, -7}
        );
        if (!negative.isPresent() ||
            negative.getAsInt() != -4) {
            throw new AssertionError("findFirst is wrong");
        }

        System.out.println("PASS: equivalent results");
        System.out.println("sum = " +
            sumPositiveLoop(
                new int[] {7, -5, 0, 1500, 42}
            )); // 1549
        System.out.println("even = " + stream);
    }
}
~~~

### 12.1. Why Verify Results Before Benchmarking?

If one approach accidentally skips 10% of the data, it can appear **faster** simply by doing less work. An incorrect algorithm is never considered an optimization. Checking outputs across varied cases (empty, negative, positive, duplicates, large sizes) is the first step to ensuring **a shared contract**.

This program does not run millions of elements or measure CPU; it only illustrates **evidence of output equivalence**. Integer summation in the example uses normal `long` addition; on `long` overflow, both methods could return sums that lack business meaning, so arithmetic policy must be added if needed.

### 12.2. Property-Based Testing Expands Coverage

For any array of integers within a safe range, the loop and primitive Stream results must match if the algorithm and overflow policy are equivalent. You can generate many arrays with fixed seeds, compare all four results, and test differing element distributions.

Property-based tests catch boundary-value bugs, yet **do not replace benchmarks**; they check correctness, not latency/GC. Conversely, JMH performance tests do not prove correctness if the four implementations do different work.

### 12.3. Self-Check on Complexity

Summing positive numbers is **O(n)** in all four approaches if all traverse the entire array. No API name turns reading every positive element in an array into O(1). Optimization mainly affects **constant factors and hardware behavior**, unless the problem itself changes (e.g., the source maintains a precomputed aggregate allowing O(1) queries after update costs).

## 13. Real-World Data Scenarios

### 13.1. API Receiving Lists of Only a Few Dozen Items

An order averages 5–30 lines, each multiplying price by quantity and summing. Prioritize **clear, domain-accurate code**. A small loop can be very efficient; a Stream with `mapToLong`/`reduce` can also be fast enough because processing time may be dominated by HTTP, JSON, and database calls.

A few microseconds difference in computation rarely matters when the overall request waits tens of milliseconds on a database. Measure **end-to-end** latency before optimizing traversal paths.

### 13.2. In-Memory Arrays of Millions of Integer Records

With millions of `int[]` elements where each is merely filtered and summed, **loops or primitive streams** are reasonable benchmark candidates. Boxed Streams add object handling; parallel streams have split/merge overhead yet can utilize cores if work is large enough.

Likely bottlenecks here are **memory bandwidth** and branch prediction, not necessarily Java line count. Measure at realistic sizes with arrays large enough to represent production cache/memory pressure.

### 13.3. Revenue Reports Grouped by Many Keys

~~~java
Map<String, Long> totalByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        Collectors.summingLong(Order::getAmountMinor)
    ));
~~~

A for-loop + `HashMap` must also compute keys, look up, sum amounts, and maintain the output Map. When comparing, remember **distinct group counts**, skew toward hot keys, null keys, and overflow policies. Using **`groupingByConcurrent`** is valid only when ordering and downstream collectors permit it; real contention must be measured.

When data resides in a database, sometimes **`GROUP BY` directly in the database** is more efficient than fetching millions of records over the network and grouping with Streams/loops. That is optimizing **where computation happens**, unrelated to Stream syntax specifically.

### 13.4. Finding One Record Matching a Condition

A service finding **the most recent failed login** does not necessarily need to `sorted` all events. If data is already time-ordered or properly indexed, short-circuiting or index queries can be used. A pipeline sorting everything just to grab one element is usually wasteful.

If source order does not mean "most recent", using `findFirst` without sorting or an index can return the wrong result. **Choose the right algorithm first**, then compare loops and Streams.

### 13.5. Converting a Large Object List to DTOs

~~~java
List<OrderDto> dtos = orders.stream()
    .map(OrderDto::fromOrder)
    .collect(Collectors.toList());
~~~

If a new DTO is created for every Order, **most allocations may come from the DTOs themselves**, which is mandatory business output. A for-loop must create them too. Meaningful performance analysis separates **cost of mapping** from **cost of traversal** using corresponding benchmarks.

### 13.6. Offset Pagination and Very Large Datasets

~~~java
List<Order> page = orders.stream()
    .skip(offset)
    .limit(pageSize)
    .collect(Collectors.toList());
~~~

On an in-memory collection, `skip` may traverse the prefix or use source-specific optimizations. Yet if total data lives in a database, loading everything into Java and skipping wastes network/memory compared to proper **LIMIT/OFFSET or keyset pagination** queries.

With very large database offsets, keyset pagination can perform better under suitable index and ordering designs; there is no single universal solution. Never use Java List benchmarks to decide database query strategies.

### 13.7. Streaming Log File Processing

Log data can exceed RAM. Using `Files.lines` inside `try-with-resources` to read line by line can save peak memory compared to loading all lines into a List. However, **`sorted`/`collect(toList)`** over the entire stream can force materializing large amounts of data, erasing streaming benefits.

Comparing with a `BufferedReader` loop is also valid if **both read, decode, and process the same source**. Account for OS I/O cache and cold/hot file states if relevant.

### 13.8. Hidden O(n²) Relationship in Streams

~~~java
// For each Order, scan all Customers to find matching ID:
List<String> joined = orders.stream()
    .map(order -> customers.stream()
        .filter(customer ->
            customer.getId().equals(order.getCustomerId()))
        .findFirst()
        .map(Customer::getName)
        .orElse("unknown"))
    .collect(Collectors.toList());
~~~

With n orders and m customers, this code can cost **O(n × m)** in the worst case. Rewriting it as two nested loops **does not fix it**. If customer IDs are unique and lookups are frequent, building a **`Map<ID, Customer>`** beforehand and looking up by key can reduce expected cost to O(n + m) (assuming good hashing), trading index memory.

This shows **optimizing algorithms and data structures can outweigh the Stream vs. for debate**.

## 14. Common Benchmark Mistakes and Anti-Patterns

### 14.1. Comparing Two Different Jobs

~~~java
// Unfair:
// Loop only counts, Stream also sorts and collects.
int count = 0;
for (int value : numbers) {
    if (value > 0) count++;
}

long streamCount = Arrays.stream(numbers)
    .filter(value -> value > 0)
    .sorted()
    .count();
~~~

Both can return the same count, yet the Stream added an **unnecessary** `sorted` step. This comparison does not prove Streams are slow; it proves **an algorithm doing extra work can be more expensive**.

Moreover, in some JDKs, `count` on a sized pipeline with `sorted` (which does not change element count) can be specially optimized, so **how many times comparators or mappers execute cannot be deduced from code alone**. To measure `sorted` cost, use a terminal operation that actually needs order, such as `collect(toList)`.

### 14.2. Building Data Inside the Measurement

~~~java
// Not measuring traversal cost alone:
// for (int repeat = 0; repeat < runs; repeat++) {
//     List<Integer> values = new ArrayList<>();
//     for (...) values.add(...);
//     values.stream().mapToLong(...).sum();
// }
~~~

This also measures List and `Integer` allocation, random generation, and GC. If the goal is **traversal cost on existing data**, build inputs in setup and reuse across variants. If the business case truly includes **parsing and loading data**, create a separate end-to-end benchmark.

### 14.3. Not Retaining or Properly Consuming Results

~~~java
// Risk of JIT eliminating unobservable computation:
// for (int i = 0; i < iterations; i++) {
//     Arrays.stream(data).filter(x -> x > 0).sum();
// }
~~~

JMH handles this via return values or `Blackhole` inside `@Benchmark` methods. Never prevent optimization by printing with `System.out` in the loop: console I/O cost can **completely swamp** pipeline cost.

### 14.4. Single `System.nanoTime` Measurement

~~~java
long start = System.nanoTime();
long total = Arrays.stream(data).asLongStream().sum();
long elapsed = System.nanoTime() - start;
~~~

This snippet can be useful as a rough diagnostic in real environments, yet **is insufficient as a reliable microsecond/nanosecond comparative benchmark**. Initial runs suffer from JIT and class loading; GC, OS scheduling, and CPU frequency vary.

### 14.5. Using Unrealistically Clean Data

One million identical numbers, all records sharing one key, or every value passing the filter may not resemble production. That distorts branches, hash distribution, duplicate handling, and memory locality. Include **uniform, skewed, sparse, duplicated, and worst-case** shapes appropriate to the domain.

### 14.6. Using `parallelStream` for Uncontrolled I/O

~~~java
// Risk when calling external APIs in the common pool:
// users.parallelStream()
//     .map(api::fetchProfile)
//     .collect(Collectors.toList());
~~~

Unbounded requests relative to connection pools, rate limits, and timeouts can slow down or deadlock system resources. If async I/O is needed, choose a client/executor with clear **max concurrency, timeouts, and retry policies**.

### 14.7. Forcing Everything into One Huge Stream

If a pipeline has many branches, inter-element state dependencies, or dozens of object-allocating operators, it can be hard to debug and optimize. Splitting into **named pure functions** makes each step testable; after profiling, genuinely costly passes can be merged.

Do not cram everything into one complex expression just to avoid a readable for-loop. **Clarity** and **correctness** are design criteria, not "dot count" in code.

### 14.8. Sharing Mutable State in Parallel Pipelines

~~~java
List<String> output = new ArrayList<>();

// Unsafe in parallel:
// names.parallelStream().forEach(output::add);
~~~

Use an appropriate collector so the runtime manages accumulation containers. A synchronized collection may avoid some races, yet **does not preserve encounter order**, does not make callbacks stateless, and can introduce contention.

### 14.9. Assuming `sorted`/`distinct` Always Traverse Everything

A terminal operation can short-circuit or optimize away callbacks that do not affect the result. Do not rely on side effects in `peek`/`map` or `sorted` comparators for mandatory work. On infinite sources, full `sorted` also cannot terminate because all input is needed to sort.

### 14.10. Forgetting to Standardize Overflow/Precision

~~~java
int sum = Arrays.stream(numbers).sum();

long wide = Arrays.stream(numbers)
    .asLongStream()
    .sum();
~~~

The two snippets **do not share the same numeric domain policy** when sums exceed `int`. When benchmarking financial or scientific math, both versions must share identical **units, overflow, precision, and rounding** policies.

### 14.11. Using Streams to Mask Expensive Database Queries

If every `map` step triggers a query to load product details, you create **N+1 queries**. Rewriting a loop as a Stream does not reduce query count. Look at **batch loading, joins, caches, projections, and data-access strategies** before optimizing Java traversal.

### 14.12. Relying on a Single Throughput Metric

A variant that is faster in one benchmark may allocate multiples more, hurt tail latency, or monopolize cores. For SLA-bound systems, evaluate **latency, throughput, allocated bytes/op, peak memory, GC pauses, and concurrency impact** according to business priorities.

## 15. Practical Decision Process

### Step 1 — Define the Correct Contract

Explicitly state input/output requirements, empty/null cases, ordering, uniqueness, overflow, and I/O. Write correctness tests before discussing performance.

### Step 2 — Pick an Algorithm with Good Complexity

If frequent key lookups are needed, build an index. If only min is needed, avoid full sorting. If 10 matching elements suffice, consider short-circuiting. Do not optimize callbacks when the main cost is O(n²).

### Step 3 — Keep Appropriate Data Units

If data is already **`int[]`**, benchmark for-loops and primitive streams before boxing. If data is already objects, do not convert to primitive arrays inside a benchmark unless seriously considering changing the data architecture.

### Step 4 — Prefer Readable APIs Outside Hotspots

If a Stream clearly expresses **filter → map → aggregate** and data is small/medium, rarely is there a need to rewrite as `for` merely on speculated overhead. If a for-loop is simpler for a sequential state machine or complex update, use a for-loop with local state.

### Step 5 — Check Intermediate Materialization

Are there unnecessary `collect`s? Boxing/unboxing? Heavy `sorted`/`distinct`/`groupingBy`? New DTO allocations? Double source traversals? Removing redundant steps or keeping structures can be easier than changing styles wholesale.

### Step 6 — Measure on Representative Data and JDK

Use JMH for micro-costs; use integration/load tests for end-to-end. Vary sizes, selectivity, group counts, duplicate ratios, key distributions, and string lengths. Measure allocation/GC, not just nanoseconds.

### Step 7 — Try Parallel Only After Correctness Is Verified

Benchmark parallel only when work is **independent, sufficiently large, CPU-bound, and reduction is valid**. Evaluate scaling against real cores, thread pool contention, and concurrent request impact.

### Step 8 — Decide, Document, and Monitor

If replacing Stream with `for` truly improves SLA or reduces resource cost on representative workloads, document **before/after, environment, benchmark, and rationale**, and keep correctness tests. If differences fall within measurement noise, prefer the clear, low-risk, maintainable option.

### Quick Decision Table

| Condition | Preferred Direction | Additional Checks |
| --- | --- | --- |
| Small data, clear pipeline | Readable Stream or for | Correctness first |
| Large primitive array, very light math | Both for and primitive stream worth measuring | JIT, locality, bandwidth |
| `List<Integer>` with heavy boxing/unboxing | Avoid new boxing where possible | Actual source structure |
| Only finding first element | Break / appropriate `findFirst` or `findAny` | Encounter order, hit position |
| Multiple stateless filters/maps | One fused pipeline usually reasonable | Avoid pointless mid-step materialization |
| `sorted` just to get min | `min`/Comparator | Different algorithm, same semantics |
| `groupingBy` many groups | Collector or map loop | Key count, skew, GC |
| Sequential stateful operations | For/fold with explicit state | Do not sneak mutable counters into map |
| Large CPU-bound batch | Benchmark parallel if independent | Pool, memory bandwidth, combiner |
| I/O/network/database dominates | Optimize I/O and queries first | Timeouts, batching, indexes, rate limits |
| Data stream exceeds RAM | Line-by-line, incremental processing | Close resources, avoid full sort |
| Strict SLA and measured hotspot | Evidence-based optimization | p95/p99, allocation, regression tests |

## 16. Practice Exercises

### Exercise 1 — Fair Comparison

Write two functions summing positive elements of an `int[]` array returning `long`: one using `for`, one using `Arrays.stream(int[])` with `IntStream`. State conditions for result equivalence, including overflow.

### Exercise 2 — Two Different Jobs

A benchmark lets a loop compute a sum, while the Stream uses `sorted`, `distinct`, and `collect(toList)`. Why can you not conclude Streams are slower than loops from this measurement? Propose two valid benchmark setups.

### Exercise 3 — Boxing

Given an `int[]` of one million elements. Compare processing diagrams of **`Arrays.stream(data).asLongStream().sum()`** and **`Arrays.stream(data).boxed().mapToLong(...).sum()`**. How does boxing affect allocation and locality? Can we assert one million new `Integer`s are always created?

### Exercise 4 — Fusion and Materialization

A pipeline has `filter → map → filter → collect(toList)`. Must it create three intermediate Lists? In what situation do two `collect` calls actually create an intermediate collection and potentially cause repeated traversal?

### Exercise 5 — Selectivity

Two datasets have the same size, but set A has 1% positive elements and set B has 90%. Why can the cost of `filter+map` or an expensive computation after `filter` differ markedly? Which cases should be included in JMH?

### Exercise 6 — Short-Circuiting

A List has one million elements, and the first element already satisfies the predicate. Compare a `for` loop with `break`, `findFirst`, and `filter+collect(toList)`. Which versions can avoid reading the whole source? If switched to parallel, what else does short-circuit optimization depend on?

### Exercise 7 — Order of filter and limit

Explain why **`filter(n>0).limit(10)`** differs from **`limit(10).filter(n>0)`**. Give a concrete input showing different results.

### Exercise 8 — sorted or min?

A system needs the record with the lowest price among hundreds of thousands of products. Compare `sorted().findFirst()` with `min(Comparator)` in algorithm and memory. What conditions on null/comparator must be checked?

### Exercise 9 — Distinct and Cardinality

Two sources each have one million elements: source A has only 10 distinct values, source B has nearly no duplicates. How might `distinct` differ in memory and hash/equality usage? Can the ordered constraint be dropped if the business must preserve first-appearance order?

### Exercise 10 — LinkedList

A `for` loop runs `i` from `0` to `n-1` calling `linkedList.get(i)`. Compare with for-each and `linkedList.stream()`. Is the main issue Stream overhead or indexed-access complexity?

### Exercise 11 — DTO Allocation

A Stream pipeline converts one million `Order`s into one million new `OrderDto`s and collects into a List. Why does a for-loop doing the same job not necessarily eliminate creating one million DTOs? What additional benchmarks are needed to find the bottleneck?

### Exercise 12 — Pre-Sizing ArrayList

A loop filters 1% of elements yet pre-sizes `ArrayList` to the full one-million size. What are the CPU/memory pros and cons? When should huge pre-sizing be avoided?

### Exercise 13 — Is Parallel Always Faster?

Given a 200-element `int[]` array with simple addition. Analyze `parallelStream` overhead. With 10 million elements and CPU-heavy per-element computation, how does the conclusion change? Why must you still measure?

### Exercise 14 — Grouping by Key

An `Order` list is grouped by region. Source A has 5 regions, source B has 500,000 regions. What differences appear in Map allocation, hash lookup, merging, and contention if `groupingByConcurrent` is chosen?

### Exercise 15 — JMH Benchmarking

State the roles of `@Benchmark`, `@Warmup`, `@Measurement`, `@Fork`, `@Param`, `@Setup`, and returning a benchmark result. Why should `Random` data generation not be placed inside each measured call if the goal is comparing traversal?

### Exercise 16 — JIT and Dead-Code Elimination

A developer runs each variant once, uses `System.nanoTime`, and ignores the result. Point out at least four reasons numbers can be wrong or unstable.

### Exercise 17 — I/O Instead of CPU

An API fetches one million records from a database and then uses a Java Stream to filter for a single region. When can the filter be pushed down to the database? Does the gain come from changing Stream to `for`, or reducing records transferred over the network?

### Exercise 18 — N² in Nested Streams

With n Orders and m Customers, scanning all Customers for each Order to find an ID. Analyze complexity and propose an improvement using `Map<ID,Customer>`. If converting the nested stream to a nested loop, does complexity change?

### Exercise 19 — Immutability and Local Mutable Variables

A `for` function uses a local `long sum` variable and returns the result without mutating inputs or outer variables. Can it be considered a pure function at the contract level? Why does FP not mean banning all local mutable variables?

### Exercise 20 — Real-Workload Measurement Plan

Propose an experimental matrix comparing Stream and `for` on realistic `Order` data: dimensions for size, selectivity, string length, cardinality, p95/p99, and memory. Distinguish JMH from load testing.

### Exercise 21 — Floating-Point Computation

Why can parallel `double` addition differ by a few bits from sequential addition? When monetary amounts must be exact, which type or arithmetic policy should be chosen before benchmarking?

### Exercise 22 — Where to Optimize

A service has 120 ms request time: 100 ms database I/O, 15 ms JSON parsing, and 5 ms Java traversal. Which part would you prioritize optimizing? If replacing Stream with `for` cuts traversal by 40%, how many ms does total request time improve in this simple additive model?

## 17. Suggested Answers and Reference Criteria

**Exercise 1.** Both methods must filter on **`value > 0`**, add into `long`, handle empty input as 0, share the same null/overflow policy, and leave the source unmodified. Example:

~~~java
static long loop(int[] values) {
    long sum = 0L;
    for (int n : values) {
        if (n > 0) sum += n;
    }
    return sum;
}

static long stream(int[] values) {
    return java.util.Arrays.stream(values)
        .filter(n -> n > 0)
        .asLongStream()
        .sum();
}
~~~

With very large data, `long` sum can overflow. These two implementations use standard `long` addition; if business rules require overflow detection, update both, e.g., using `Math.addExact` with an appropriate reduction instead of silent wraparound `sum`.

**Exercise 2.** Unfair because Stream adds sort/distinct/collect. First option: compare two functions **both filtering and summing**. Second option: compare two functions **both filtering, deduplicating, sorting, and building a List**, one using collection utilities/loops and one using Streams. Final results must match in order/elements.

**Exercise 3.** Primitive Stream holds `int`, needing no wrapper per value. Boxed Stream uses `Integer` references, potentially needing objects/indirection and increasing allocation/GC. One cannot claim one million elements always create one million new `Integer`s, because caching and JIT escape analysis can intervene.

**Exercise 4.** A stateless filter/map chain can fuse and avoid creating a List after each step. However, **`collect` followed by creating a new stream** definitely materializes an intermediate result as requested by the author; traversing a new collection or re-reading the source can increase total passes.

**Exercise 5.** When only 1% pass the filter, expensive downstream work runs rarely; when 90% pass, it runs much more often. Benchmarks should include 1%, 10%, 50%, 90% or rates from real statistics, along with position distributions and value patterns; not just an all-positive input.

**Exercise 6.** `for` with `break` and `findFirst` can stop early, whereas `collect(toList)` must build all matching results. Parallel `findFirst` must preserve encounter order on ordered sources and may process extra elements before stopping; it does not promise calling the predicate only up to the first element.

**Exercise 7.** Given **[-1, 1, -2, 2, 3, ...]** where the first 10 elements contain only 2 positive numbers, `filter` before `limit` may read past position 10 to get up to 10 positives; `limit` before `filter` inspects only the first 10 source elements. Never reorder just to save CPU if it changes the result.

**Exercise 8.** `sorted` to get min may cost O(n log n) and store elements to sort, whereas `min` runs linearly O(n) keeping only the smallest candidate. The comparator must be consistent and match the contract, and nulls handled per policy; never pass nulls into an unsupported comparator.

**Exercise 9.** With 10 distinct values, duplicate-tracking state has small cardinality; with nearly one million unique values, state memory can be large. If the domain requires preserving first-appearance encounter order, you cannot drop the ordering constraint and expect identical output.

**Exercise 10.** `LinkedList.get(i)` inside an indexed loop can cause O(n²). For-each/Iterator or `linkedList.stream` traverses linearly. The main mistake is **how data is accessed**, not that `for` is inherently slower than Stream.

**Exercise 11.** If one new DTO per Order is required, a loop must still allocate DTOs just like Stream. Separate measurements into **mapping alone**, **traversal without DTO creation**, **traversal + DTO + collect**, and **GC/allocation** to find the real cost.

**Exercise 12.** Pre-sizing avoids capacity growth and internal array copies when the result is large. Yet if only 1% are kept, sizing to full input holds excessive space, creating memory pressure. Use selectivity estimates or default capacity when large pre-sizing shows no measured benefit.

**Exercise 13.** For 200 simple additions, splitting/merging tasks can cost more than adding. For 10 million CPU-heavy elements, parallel is worth testing if elements are independent, multiple cores and bandwidth exist, and reduction is valid. You must still measure because scheduling, allocation, cache, and server throughput can yield smaller speedups than expected.

**Exercise 14.** Few keys can cause contention on a concurrent map; many keys increase map allocation/hashing costs and can make merging multiple Maps expensive. Group sizes, key skew, and classifier stability dictate cost paths. `groupingByConcurrent` is not inherently better than `groupingBy`.

**Exercise 15.** `@Benchmark` marks the measured operation; `@Warmup` warms JIT; `@Measurement` collects timing data; `@Fork` isolates JVMs; `@Param` tests configurations; `@Setup` builds data outside the operation. Returning results or `Blackhole` prevents dead-code elimination. `Random` inside the operation turns the test into **data generation + processing**, differing from measuring traversal alone.

**Exercise 16.** Likely culprits: cold JIT/class loading, OS scheduling, GC pauses, CPU frequency/turbo, dead-code elimination, unstabilized cache, differing inputs, and timing overhead. One `System.nanoTime` run cannot establish whether small differences are reliable. Use JMH and document the environment.

**Exercise 17.** If business rules translate to database predicates with suitable indexes/queries, filtering at the database cuts rows sent over the network, parsing, and Java RAM. The primary gain comes from **filter pushdown and data reduction**, not swapping Stream for `for`.

**Exercise 18.** Scanning all Customers for each Order has worst-case cost O(n × m). Pre-building a `Map<CustomerId,Customer>` takes O(m) expected time and O(m) memory, then each Order lookup takes O(1) expected time, totaling O(n + m) with good hashing. Changing a nested Stream to a nested loop remains O(n × m).

**Exercise 19.** Yes. A local accumulator owned inside the function has no side effects observable outside the result; identical immutable inputs yield identical outputs. FP emphasizes **referential transparency of interfaces and controlling side effects**, not forbidding all temporary variables in physical implementations.

**Exercise 20.** Example design table:

| Data Dimension | Cases |
| --- | --- |
| Size | 10, 100, 10,000, 1,000,000, and production levels |
| Selectivity | 1%, 10%, 50%, 90%, 100% |
| Cardinality | 5, 500, 50,000 distinct keys |
| Source | int[], ArrayList<Order>, real sources |
| Strings | Short, long, varied Unicode/characters |
| Operations | sum, filter+collect, grouping, sort, findFirst |
| Metrics | latency/operation, throughput, bytes/op, GC |

JMH measures small operations under controlled settings. Load tests measure request p95/p99, contention, I/O, and GC when serving real concurrent request loads.

**Exercise 21.** Floating-point has rounding; `double` addition is not strictly bitwise associative. Different parallel splitting and merging can alter results in low bits or more if cancellation occurs. For money, prefer **minor units in `long` with overflow checks**, or `BigDecimal` with clear precision/scale/rounding and units. Ensure both variants share **the same arithmetic contract** before comparing performance.

**Exercise 22.** In the simple additive model, 40% of 5 ms is **2 ms**, reducing the request from 120 ms to roughly **118 ms** assuming no side effects. That is only about **1.67%** of total time, before accounting for noise and I/O variance. Usually check the 100 ms database time first; however, if traversal becomes a CPU hotspot across thousands of concurrent requests, evaluate system-wide CPU too, not just one request's share.

## 18. Summary: Measure Before Optimizing, Preserve Semantics

### Core Rules

1. **Streams are neither inherently slower nor faster than `for`** in all cases. Results depend on source, N, data, JIT, algorithm, and hardware.
2. **Algorithmic complexity takes priority over syntax**: `min` usually beats `sorted` when only min is needed; Map lookup beats repeated linear scans for frequent key queries.
3. **Stateless `map`/`filter` usually fuse** without building a list per step; however, `sorted`, `distinct`, and `collect` carry their own state and memory.
4. **Use primitive streams** when sources/outputs are primitive numbers; boxing has potential overhead, though actual allocations depend on the JVM.
5. **Data locality and source type matter**: `int[]` differs from `ArrayList<Integer>` and `LinkedList`; do not blame all differences on Stream.
6. **Short-circuiting depends on data distribution**; `findFirst`/`anyMatch`/`limit` can save substantial work, though not every case stops early.
7. **Parallelism has overhead and resource limits**; do not switch to parallel just because code uses Streams. Requires valid reduction and benchmarks under representative load.
8. **Correctness before performance**: match inputs, outputs, ordering, overflow, precision, and side effects.
9. **JMH for microbenchmarks, load tests for systems**; never use one `System.nanoTime` call to conclude small differences.
10. **FP and performance can cooperate**: immutable value APIs externally, controlled local state inside hot loops, and explicit I/O boundaries.

### Process Flowchart

~~~mermaid
flowchart TD
  A["Performance issue?"] --> B{"Profiled hotspots yet?"}
  B -->|"No"| C["Profile: CPU, allocation, GC, I/O"]
  C --> B
  B -->|"Yes"| D["Verify both algorithms share semantics"]
  D --> E{"Algorithm / source optimal?"}
  E -->|"No"| F["Index, filter early, reduce sorting, improve data layout"]
  E -->|"Yes"| G["Benchmark for vs primitive Stream vs boxed Stream"]
  F --> G
  G --> H{"Beneficial to run parallel?"}
  H -->|"Maybe"| I["JMH + concurrent workload + check reduction"]
  H -->|"No"| J["Choose clear, testable code"]
  I --> K["Compare latency, throughput, allocation, GC"]
  J --> K
  K --> L["Document evidence, keep regression tests"]
~~~

### Code Review Checklist

| Question | Why Ask It |
| --- | --- |
| Do both versions have the same results and contract? | Avoid benchmarking wrong algorithms |
| Are there unnecessary `sorted`/`distinct`/`collect` ops? | Remove large unneeded costs |
| Is there boxing or new object creation? | Identify true allocations |
| Is the source an array or an object List? | Differences in locality and splittability |
| Are selectivity and hit positions representative? | Affects short-circuiting/branching |
| Must encounter order be preserved? | Affects parallel and stateful operations |
| Are there overflow or precision bugs? | Do not optimize by changing meaning |
| Did the benchmark warm up, fork, and consume results? | Improve measurement reliability |
| Were GC, bytes/op, and p99 measured when needed? | Avoid optimizing mean latency alone |
| Does the gain justify added code complexity? | Maintain long-term maintainability |

**Conclusion:** Streams express higher-order functional transformations clearly, while loops allow direct control over local operations. **Both have a place in good software design.** What needs optimizing is not "how many lambdas exist" but **the total actual work performed, how data is stored and moved, resources consumed, and result correctness**. With fair benchmarks on realistic data, choosing between Streams and loops becomes evidence-based rather than prejudice-based.

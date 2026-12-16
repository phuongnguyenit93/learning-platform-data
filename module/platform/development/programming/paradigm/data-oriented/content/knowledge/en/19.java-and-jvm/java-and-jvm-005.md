# Comparing Direct Loops, Iterators, and Streams by Workload

In **DATA_ORIENTED_PROGRAMMING**, the same data-processing operation can be written with a direct `for` loop, an `Iterator`, or the **Java Stream API**. All of them can produce the correct result, yet they differ in how they express intent, support early exit, add abstraction layers, traverse data structures, and enable JVM optimizations. As workload size grows, differences in **memory layout**, **boxing/unboxing**, object counts, locality, and parallel execution sometimes matter even more than loop syntax choices.

This lesson belongs to the **Java and JVM** chapter of the **DATA_ORIENTED_PROGRAMMING** module: learning to express explicit data contracts, reduce unnecessary mutable state, separate processing from data models, and reason about caches, ECS, batching, and SIMD through measurement. The central question is not "is Stream or for fastest?", but **"for a given dataset, operation, and maintainability goal, which traversal fits best?"**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **indexed loops**, `for-each` loops, `Iterator<T>`, `PrimitiveIterator`, `Stream<T>`, and primitive streams such as `IntStream`.
- Compare them by workload: small sets, large sets, sequential scans, early exit, multi-step transforms, modifying/removing during traversal, and CPU-bound tasks.
- Explain why `int[]`, `ArrayList<Integer>`, and `LinkedList<Integer>` differ in memory characteristics and access costs.
- Write a complete Java 17 program computing the exact same result across traversal styles with identical input contracts and arithmetic rules.
- Recognize **boxing**, `mapToLong`, Stream laziness, intermediate vs. terminal operations, `Spliterator` splitting capability, and `parallelStream` pitfalls.
- Distinguish what the JVM **can** optimize via inlining, JIT, and escape analysis from what is **not guaranteed** regarding SIMD or runtime speed.
- Design fair JMH benchmarks with controlled baselines, measuring allocation, GC, and data conversion costs as well.

## 2. Before Choosing Syntax: Define the Work

Suppose a system processes decoded integer sensor readings. Simple business rule:

> Traverse all values, keep only **non-negative** values, sum them into a `long` total, and do not mutate input data.

For `[4, -1, 7, 0, -3, 12]`, the result is `23L`. Regardless of implementation style, we must preserve the same contract:

1. Every valid element is examined exactly once.
2. Negative numbers are skipped; `0` is accepted.
3. Return `long` to avoid `int` overflow when summing many `int` values.
4. Do not mutate the source array or collection.
5. `null` input is rejected. For `Integer` lists, the contract additionally specifies **elements must not be `null`**.

If the goal changes to "find the first matching element," "remove elements while iterating," "group by key," or "update one million entity positions," the best loop structure may change. Therefore, **put the operation and data characteristics ahead of API preferences**.

### Quick Comparison Table

| Criterion | Direct `for` Loop | `Iterator` / `for-each` | Sequential `Stream` |
| --- | --- | --- | --- |
| Expressing control flow | Explicit per-element stepping, easy `break`/`continue` | Decouples traversal from storage | Expresses `filter/map/reduce` pipelines |
| Indexed access | Convenient for arrays/`RandomAccess` lists | No index required | Does not typically expose indexes directly |
| Producing new results | Manual buffer and write control | Manual buffer and write control | `map`, `collect`, `toList` convenient when needed |
| Early exit | `break`/`return` | `break`/`return` | `findFirst`, `anyMatch`, `limit` |
| Safe removal during traversal | Must handle structure shifts carefully | `Iterator.remove()` if supported | Should not mutate source inside pipeline |
| Primitive elements | `int[]` operates directly | Generic collections use wrappers; `PrimitiveIterator` exists | `IntStream`, `LongStream`, `DoubleStream` avoid boxing in primitive pipelines |
| Speed | Depends on data, operations, and JIT | Depends on iterator/collection | Depends on pipeline, source, JIT, and collector |

No row in the table claims one column is **always** fastest. For simple numeric loops, low-level constructs keep overhead explicit; for multi-step transformations, declarative APIs can be easier to read and less error-prone. Clarity and speed must be weighed together.

## 3. Direct Loops: Explicit Index Control

With a primitive array, we know the length and direct element access:

```java
static long sumNonNegativeArray(int[] values) {
    java.util.Objects.requireNonNull(values, "values");
    long sum = 0L;
    for (int i = 0; i < values.length; i++) {
        int value = values[i];
        if (value >= 0) {
            sum += value;
        }
    }
    return sum;
}
```

Characteristics:

- `int[]` holds **primitive values** indexed directly in the array payload; on typical JVMs, element data is contiguous.
- The `for` loop makes the `0..length-1` order explicit, convenient when reading **aligned columns** such as `positionX[i]` and `velocityX[i]`.
- The JIT **may** hoist length checks, eliminate bounds checks, inline small operations, or auto-vectorize suitable loop shapes. Actual results depend on JVM version, data, and conditions.
- When multiple error cases or in-place updates appear, the author is responsible for maintaining index, write-permission, and post-error state contracts.

Indexed loops on **`ArrayList`** are also reasonable because `get(i)` has `O(1)` access cost in standard implementations. However, never blindly carry that pattern over to every `List` implementation.

## 4. `Iterator` and `for-each`: A Traversal Contract Instead of Indexes

`Iterator<T>` represents a logical traversal cursor over elements:

```java
static long sumNonNegativeIterator(java.util.List<Integer> values) {
    java.util.Objects.requireNonNull(values, "values");
    long sum = 0L;
    java.util.Iterator<Integer> it = values.iterator();
    while (it.hasNext()) {
        int value = it.next(); // unboxes Integer to int
        if (value >= 0) {
            sum += value;
        }
    }
    return sum;
}
```

A `for-each` loop is usually shorter:

```java
static long sumNonNegativeForEach(java.util.List<Integer> values) {
    long sum = 0L;
    for (int value : values) {
        if (value >= 0) {
            sum += value;
        }
    }
    return sum;
}
```

For **`Iterable`**, enhanced `for` translates semantically into iterator usage; for **arrays**, enhanced `for` uses indexed traversal. Consequently, `for (int x : array)` and `for (Integer x : list)` **do not share the same data cost**, even though their syntax looks similar.

Advantages of iterators:

- Does not depend on the collection offering `get(i)`.
- Works naturally for `LinkedList`, tree structures, query cursors, or collections with custom traversal.
- Some iterators support `remove()` to delete the last returned element while adhering to the collection's contract.
- The traversal contract hides storage layout, allowing aggregate code to work across collection types.

Costs/limitations:

- With `Iterator<Integer>`, each element read is an `Integer` requiring **unboxing** when arithmetic needs `int`; wrappers already exist in the source, so `next()` does not necessarily allocate new ones.
- The iterator itself may be a separate object, and `hasNext/next` calls may rely on inlining to minimize overhead.
- A typical iterator is **single-pass**; to iterate again, obtain a new iterator.
- Most standard collection iterators disallow **arbitrary structural modification** of the source during traversal outside the supported protocol.

### `Iterator.remove` Does Not Mean Arbitrary Modification

```java
java.util.List<Integer> numbers =
    new java.util.ArrayList<>(java.util.List.of(1, 2, 3, 4));
java.util.Iterator<Integer> it = numbers.iterator();
while (it.hasNext()) {
    if ((it.next() & 1) == 0) {
        it.remove();
    }
}
System.out.println(numbers); // [1, 3]
```

This is a valid single-threaded `ArrayList` iterator operation when no structural changes occur outside the iterator. However, `Iterator.remove()` is an **optional** operation: unmodifiable lists may throw `UnsupportedOperationException`. `ConcurrentModificationException` in *fail-fast* iterators is only a **best-effort bug detector**, not a synchronization mechanism or guarantee of thread safety.

## 5. Java Stream: Describing Transformations Without Immediate Execution

Given a `List<Integer>`, the expression:

```java
long total = values.stream()
    .filter(value -> value >= 0)
    .mapToLong(Integer::longValue)
    .sum();
```

consists of:

- **Source:** `values.stream()` obtains an element stream backed by the source structure.
- **Intermediate operations:** `filter` retains elements satisfying the predicate; `mapToLong` converts `Integer` to primitive `long`.
- **Terminal operation:** `sum()` consumes the pipeline and returns the result.

A typical Stream pipeline is **lazy**: declaring `filter` or `map` does not scan the entire source until an appropriate terminal operation executes. Some stateful intermediate operations like `sorted` or `distinct` may require buffering or tracking state when the terminal runs.

```java
java.util.stream.Stream<Integer> pipeline =
    values.stream().filter(v -> v > 5); // Data has not been processed yet.
long count = pipeline.count();          // Terminal operation.

// pipeline.count(); // Invalid: stream has already been operated upon/consumed.
```

**A Stream is a single-use pipeline**, not a collection that can be traversed repeatedly. To run again, create a new stream from the source. When the source is mutable, define when data is stabilized; never assume calling `stream()` creates an isolated snapshot of a collection.

### Distinguishing a Stream from a Materialized Result List

```java
java.util.List<Integer> positives = values.stream()
    .filter(v -> v >= 0)
    .toList(); // Java 16+: creates an unmodifiable result list.
```

If the goal is simply computing a sum, do not build an intermediate `toList()` and then loop over it to sum: doing so can allocate and retain `O(K)` extra elements where `K` is the filtered count. Calling `mapToLong(...).sum()` directly expresses the operation and lets the pipeline run without materializing a filtered list.

`Stream.toList()` returns a list unmodifiable via the `List` API; it does not make **mutable element objects** deeply immutable. Meanwhile, `Collectors.toList()` makes no API guarantees about the exact list implementation, mutability, or allocation strategy.

## 6. Complete Java 17 Example: Comparing the Same Computation

Place the following code in `LoopFormsDemo.java`. No dependencies outside JDK 17 are required. We intentionally enforce **the exact same `value >= 0` filter and `long` sum** across all traversal styles, then verify they return identical results.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class LoopFormsDemo {
    static long sumArrayDirect(int[] values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (int i = 0; i < values.length; i++) {
            int value = values[i];
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumArrayIntStream(int[] values) {
        Objects.requireNonNull(values, "values");
        return Arrays.stream(values)
            .filter(value -> value >= 0)
            .asLongStream()
            .sum();
    }

    static long sumListIndexed(ArrayList<Integer> values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (int i = 0; i < values.size(); i++) {
            int value = values.get(i);
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumListIterator(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (Iterator<Integer> it = values.iterator(); it.hasNext();) {
            int value = it.next();
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumListForEach(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        long sum = 0L;
        for (int value : values) {
            if (value >= 0) sum += value;
        }
        return sum;
    }

    static long sumListStream(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        return values.stream()
            .filter(value -> value >= 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    public static void main(String[] args) {
        int[] source = {4, -1, 7, 0, -3, 12};
        ArrayList<Integer> boxed = new ArrayList<>(source.length);
        for (int value : source) boxed.add(value);

        long[] results = {
            sumArrayDirect(source),
            sumArrayIntStream(source),
            sumListIndexed(boxed),
            sumListIterator(boxed),
            sumListForEach(boxed),
            sumListStream(boxed)
        };
        for (long result : results) {
            if (result != 23L) {
                throw new AssertionError("Inconsistent results");
            }
        }
        System.out.println(Arrays.toString(results));
        // [23, 23, 23, 23, 23, 23]
        System.out.println(Arrays.toString(source));
        // [4, -1, 7, 0, -3, 12]: input unchanged.
    }
}
```

All functions share the non-null input contract. For `List<Integer>`, the example assumes **no `null` elements**: unboxing or predicate evaluation would fail on `null`. For untrusted inputs, validate at the boundary or define an explicit "skip null" policy and apply **that exact same policy across every variant**.

Here, you **must not** directly compare `sumArrayDirect(source)` timing against `sumListStream(boxed)` and blame `for` vs. Stream syntax, because the two methods use **two different data representations**. Those are two separate experiments: comparing traversal styles over **the same `ArrayList<Integer>`**, and comparing direct loops vs. **`IntStream` over the same `int[]`**.

## 7. Fair Comparison: Keep the Input Structure Constant

### Experiment A: One `ArrayList<Integer>`, Three Traversal Styles

Over the exact same existing list, compare:

1. `for (i = 0; i < list.size(); i++) list.get(i)`.
2. `Iterator<Integer>` or enhanced `for`.
3. `list.stream().filter(...).mapToLong(...).sum()`.

All three must read `Integer` references and unbox them to compute the sum. They differ in iterator creation/usage, lambda/pipeline mechanics, and how the JIT inlines them; they do **not** differ in the source being an array of references to wrappers.

### Experiment B: One `int[]`, Two Traversal Styles

Over the exact same primitive array, compare:

1. Indexed `for` over `int[]`.
2. `Arrays.stream(int[])` producing an **`IntStream`**, filtering, then `.asLongStream().sum()`.

This branch **does not require boxing every number into `Integer`**. Thus, it isolates Stream API overhead from wrapper-data overhead. Avoid `Arrays.stream(values).boxed()` only to turn around and call `mapToInt`, unless an intermediate API truly needs objects.

### Experiment C: Same Problem, Two Representations

Only after measuring A and B should you compare `ArrayList<Integer>` against `int[]` to answer the separate question: **the cost of data layout and boxing**. If incoming data starts as an object list, converting to a primitive array takes copy/validation time; a real pipeline benchmark must **include the conversion cost**.

## 8. `ArrayList`, `LinkedList`, and `RandomAccess`: Same API, Different Costs

One of the biggest traps is using indexed traversal for every `List`:

```java
for (int i = 0; i < list.size(); i++) {
    Integer value = list.get(i);
    // ...
}
```

For `ArrayList`, `get(i)` has `O(1)` indexed access cost in standard implementations. For `LinkedList`, `get(i)` walks nodes from whichever end is closer; a loop calling `get(i)` for every `i` can degrade to **`O(N²)`**.

Conversely, an iterator on `LinkedList` advances from the current node and traverses the list in **`O(N)`**. Thus, "the `for` loop is slow" can actually stem from **picking the wrong access pattern for the source structure**, not from the loop construct itself.

| Data Source | Appropriate Access Pattern | Key Points to Remember |
| --- | --- | --- |
| `int[]`, `float[]`, `double[]` | Indexed loop, enhanced `for`, primitive stream | Contiguous primitive payload on typical JVMs |
| `ArrayList<T>` | Indexed, iterator, stream | Contiguous reference array; referenced objects are not guaranteed contiguous |
| `LinkedList<T>` | Sequential iterator or stream | Per-node overhead and links; repeated `get(i)` can be `O(N²)` |
| `HashSet<T>` | Iterator/stream | No indexed access; iteration order has no default business guarantee |
| `TreeSet<T>` | Iterator/stream in sorted set order | Tree-based traversal, not contiguous array |
| `Map<K,V>` | `entrySet()`, iterator, stream over entries | Avoid `keySet()` + `get(key)` when entries can be read directly |

Java's `RandomAccess` interface is a **marker** indicating random access may suit an algorithm, not a proof of constant latency across every implementation. When writing library functions taking a general `List<T>`, iterators are usually safer than a `get(i)` loop when the concrete list type is unknown.

## 9. Boxing, Objects, and Memory Locality

An `int[]` stores 4-byte `int` elements. With `N = 10,000,000`, the **primitive data payload alone** is:

```text
10,000,000 × 4 = 40,000,000 bytes = 40 MB (decimal)
```

An `ArrayList<Integer>` has a backing array holding **references** to `Integer` objects; wrappers carry object metadata (unless cached/shared or optimized away by the runtime in a specific context). Assuming 4-byte compressed references and an illustrative 16-byte separately allocated `Integer` object, references and objects could total roughly:

```text
10,000,000 × (4 + 16) = 200,000,000 bytes
```

**200 MB is an illustrative calculation**, not a size guaranteed by Java or `ArrayList`: headers, alignment, compressed oops, wrapper caching, backing array capacity, and GC all depend on the environment. Small repeated values may share cached `Integer` objects; some intermediate allocations may be eliminated by the JIT. At the contract level, however, `List<Integer>` remains a collection of **references**, not an automatically inlined `int[]`.

For loops reading only one numeric field, contiguous primitive data generally favors **spatial locality**, hardware prefetching, and avoiding unrelated objects. For objects with many business attributes or small sets, lists may be far easier to read and completely fast enough. Base decisions on **full-pipeline** cost and actual workload.

## 10. `filter`, `map`, `reduce`: Expressing Multi-Step Pipelines with Streams

When processing has several independent stages, Streams can make the contract easy to inspect:

```java
record Reading(String sensorId, int temperatureCenti) {}

long totalAboveZero = readings.stream()
    .filter(reading -> reading.temperatureCenti() > 0)
    .mapToLong(Reading::temperatureCenti)
    .sum();
```

With a `for` loop, we can express the exact same logic without allocating intermediate collections:

```java
long total = 0L;
for (Reading reading : readings) {
    int value = reading.temperatureCenti();
    if (value > 0) {
        total += value;
    }
}
```

Stream's strength lies in expressing **transformation pipelines**, especially with `map`, `filter`, `flatMap`, `groupingBy`, and `anyMatch`. Still, common mistakes arise:

- Writing `filter(...).toList().stream().map(...).toList()` creates unnecessary intermediate collections; use a single pipeline when possible.
- Using `map` to append to an external `ArrayList` as a side effect hurts readability and breaks under parallel streams.
- `sorted` must inspect relevant elements before emitting sorted output, increasing memory usage with source size.
- `distinct` must track seen values by equality semantics; state grows with the number of distinct keys.
- `reduce` with incompatible identity/accumulator/combiner functions can yield wrong results in parallel execution.

**Note on pure functions:** lambdas that do not mutate external state are easier to test and give the runtime execution flexibility. Yet "no side effects" does not automatically guarantee a fast pipeline; allocations, data layout, and algorithms still matter.

## 11. Early Exit: Find One Value or Compute Everything?

Not every task needs to scan all `N` elements. For example, finding the first value exceeding a threshold:

```java
int threshold = 100;

// Direct loop:
Integer foundLoop = null;
for (int value : values) {
    if (value > threshold) {
        foundLoop = value;
        break;
    }
}

// Stream over List<Integer>, preserving encounter order:
java.util.Optional<Integer> foundStream =
    values.stream().filter(v -> v > threshold).findFirst();
```

If a matching element sits near the start, both approaches **can short-circuit**. Direct loops express `break` clearly. `findFirst()` is a short-circuiting terminal operation respecting encounter order; `findAny()` has a looser contract and is especially suited when you **do not need** the first element in order.

For datasets lacking deterministic order (e.g., `HashSet`), "first" is not necessarily a stable business choice. If the specification requires the element with the smallest ID, encode that rule with a comparator or appropriate algorithm instead of relying on incidental traversal order.

`limit(k)` can also short-circuit in some pipelines, though stateful operations or ordered parallel pipelines may perform more work than expected. Check each operation's contract rather than assuming it processes strictly `k` elements.

## 12. How Do Primitive Streams Differ from `Stream<Integer>`?

Java provides `IntStream`, `LongStream`, and `DoubleStream` to represent pipelines over **primitive values**:

```java
int[] values = {1, -2, 3, 4};

long primitiveSum = java.util.Arrays.stream(values)
    .filter(v -> v >= 0)
    .asLongStream()
    .sum(); // 8

long boxedSum = java.util.Arrays.stream(values)
    .boxed()
    .filter(v -> v >= 0)
    .mapToLong(Integer::longValue)
    .sum(); // also 8, but introduces wrappers into the pipeline
```

Both produce the same numeric result, yet the `boxed()` branch introduces an `Integer` stream at the API level. The JIT may optimize away some allocations, but **never box solely to keep doing numeric math** unless a generic API demands it.

Another bug:

```java
int dangerous = java.util.Arrays.stream(values).sum();
```

`IntStream.sum()` returns **`int`**, so sums can overflow under Java integer arithmetic. `asLongStream().sum()` uses `long`, which is safer for summing many `int`s; `long` also has limits and does not automatically check overflow. In this lesson, array/list size is bounded by Java `int` length, so the sum of non-negative `int`s in a single valid array still fits within `long`; for `LongStream` sources or combined datasets, evaluate limits separately.

### `PrimitiveIterator` When Avoiding Boxed `Iterator`

The JDK provides `PrimitiveIterator.OfInt` with `nextInt()`. For example:

```java
java.util.PrimitiveIterator.OfInt it =
    java.util.Arrays.stream(values).iterator();
long sum = 0L;
while (it.hasNext()) {
    int v = it.nextInt();
    if (v >= 0) sum += v;
}
```

In this snippet, the iterator comes from **an `IntStream`**, so do not use it as a benchmark of "a simple iterator independent of Stream" and claim all iterators share the same cost. It demonstrates that **iterator interfaces also have primitive variants**; the source and iterator construction still affect performance.

## 13. JVM: Why Performance Results Can Be Surprising

The JVM executes code via an interpreter and JIT compilers, specializing hot paths based on observed runtime profiles. On common JVMs:

- **Inlining:** calls to `get(i)`, `hasNext()`, `next()`, or small lambdas can be inlined when the runtime identifies suitable targets and conditions.
- **Escape analysis / scalar replacement:** temporary objects that do not escape may be optimized away, making real allocation differ from `new` sites in source.
- **Bounds-check elimination:** the JVM can remove array bounds checks when loop ranges are proven safe.
- **Loop optimizations:** compilers can unroll loops and, for suitable numeric loops, **auto-vectorize** operations.
- **Tiered compilation / warm-up:** early executions may run unoptimized machine code compared to steady state after sufficient warm-up.

However, no Java specification guarantees that a `Stream` will always inline down to a `for` loop, nor that an arbitrary `int[]` loop will emit SIMD instructions. Branches, exceptions, non-inlined calls, or complex data dependencies can restrict optimizations.

Consequently, the exact same source code can yield different numbers across JDKs, GCs, heap configurations, CPUs, thread counts, and data shapes. A one-shot benchmark with `System.nanoTime()` mostly reflects warm-up, JIT compilation, GC, or OS scheduler noise rather than real differences among three traversal APIs.

## 14. `parallelStream`: Parallel Does Not Always Mean Faster

Java Streams can execute as parallel pipelines:

```java
long result = java.util.Arrays.stream(values)
    .parallel()
    .filter(v -> v >= 0)
    .asLongStream()
    .sum();
```

A parallel stream must **split data into chunks**, schedule tasks, and merge results. The source's `Spliterator` governs traversal and splitting; characteristics like `SIZED`, `SUBSIZED`, and `ORDERED` affect execution strategy. Arrays and certain collections split far better than node-linked structures.

### When Is It Worth Trying?

- Dataset is large enough, and per-element work is **independent and CPU-bound** with substantial cost.
- Aggregation uses a valid associative combiner; no side effects on shared mutable state.
- The source splits efficiently and is not primarily bottlenecked on memory bandwidth.
- The environment has spare CPU cores and is not saturated by competing workloads.

### Common Pitfalls

**Mutating external state:**

```java
// Wrong: ArrayList is not safe as a concurrent write target like this.
java.util.List<Integer> output = new java.util.ArrayList<>();
values.parallelStream()
    .filter(v -> v >= 0)
    .forEach(output::add);
```

`forEach` runs across multiple threads and an unsynchronized list can suffer data races, lost elements, or corrupted internal state. Use proper terminal operations like `toList()` or reduction-safe collectors, or partitioned buffers with explicit write ownership; do not slap `synchronized` around `add` and expect parallel speedups.

**Ordering and floating-point arithmetic:** `forEach` on a parallel stream does not preserve encounter order; `forEachOrdered` enforces order rules at the cost of coordination overhead. For floating-point sums, reduction order changes rounding error. If business rules require bitwise-deterministic outputs, design an explicit deterministic reduction.

**Freshness and data isolation:** pipelines do not create snapshots automatically; if the source collection is mutated concurrently outside contract, results can be wrong or fail. Stabilize data boundaries before running.

**Shared execution pools:** parallel streams typically use the common fork-join pool, sharing threads with other tasks in the process. Do not use them blindly for blocking I/O or server workloads requiring strict resource isolation without evaluating system-wide impact.

## 15. The Stream API Does Not Equal Bounded-Memory Big-Data Streaming

The name **Stream** often misleads learners: calling `.stream()` on an in-memory `List` **does not make that list vanish from RAM**. If you first call `readAllLines()` or load an entire database table into a list and then call `list.stream()`, the large dataset is already materialized.

Some sources provide streaming I/O closer to bounded memory, such as `Files.lines(path)`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

try (Stream<String> lines = Files.lines(Path.of("readings.txt"))) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println(count);
}
```

`Files.lines` must be **closed** with `try-with-resources`. This example scans line by line to count without intentionally retaining every line, yet **it is not an absolute memory bound** for all inputs: huge lines, parsers, `sorted`/`distinct`, collectors, or aggregation state can still consume large amounts of RAM. Enforce record-size limits, error handling, and backpressure at readers/writers when inputs may be untrusted.

For SQL, use genuine driver cursors or pagination rather than assuming calling `.stream()` on a materialized result list solves memory peaks. For batch data, separate **fetch → validate → compute → publish**; the traversal API is only one piece of the pipeline.

## 16. Locality, SoA, ECS, and SIMD: Bigger Impact Than Loop Syntax

Suppose an ECS system updates positions by velocity:

```text
x[i] = x[i] + vx[i] * dt
y[i] = y[i] + vy[i] * dt
```

If data is stored as **SoA** with `float[] x`, `float[] y`, `float[] vx`, `float[] vy`, an indexed loop scans contiguous primitive columns:

```java
static void advance(
    float[] x, float[] y,
    float[] vx, float[] vy,
    float dt
) {
    int n = x.length;
    if (y.length != n || vx.length != n || vy.length != n) {
        throw new IllegalArgumentException("Column lengths do not match");
    }
    if (!Float.isFinite(dt)) {
        throw new IllegalArgumentException("dt is not finite");
    }
    for (int i = 0; i < n; i++) {
        x[i] += vx[i] * dt;
        y[i] += vy[i] * dt;
    }
}
```

This function **mutates in place**. Callers must grant exclusive write ownership over `x/y` and ensure columns do not alias in ways that alter semantics (e.g., passing the same array for `x` and `vx`). Moreover, finite `dt` does not guarantee finite outputs: large inputs can still overflow float range. To guarantee batch atomicity on invalid values, validate upfront or compute into output buffers before publishing.

In ECS, the top priority is that `x[i]` and `vx[i]` belong to **the same entity**. Two sparse sets with different dense orders must never be zipped directly by `i`; use archetype-aligned component tables or look up entity IDs properly. **Data mapping correctness precedes SIMD optimization.**

An `IntStream.range(0, n)` can also express the transformation:

```java
java.util.stream.IntStream.range(0, x.length).forEach(i -> {
    x[i] += vx[i] * dt;
    y[i] += vy[i] * dt;
});
```

However, the `forEach` version does not automatically vectorize better or run faster. With `.parallel()`, you must also verify zero aliasing, zero structural mutations, disjoint index partitions, and proper write permissions per system/worker. On very hot paths, **layout, bytes touched, sequential access, and ownership rules** can dominate speed far more than choosing `Iterator` vs. `Stream` syntax.

## 17. Choosing by Dataset Size and Workload Type

| Workload | Reasonable Starting Choice | What to Measure or Verify |
| --- | --- | --- |
| Under a few hundred elements, simple check | Use whichever is **clearest** to the team | Do not micro-optimize cold paths |
| One million `int`s, summed repeatedly | `int[]` loop or `IntStream` | JIT, boxing, ns/op, materialization cost |
| `ArrayList<Integer>`, simple filter/map/reduce | Loop or sequential stream | Compare on same list, allocations, and GC |
| `LinkedList<T>`, full traversal | Iterator/`for-each`/sequential stream | Avoid repeated `get(i)` causing `O(N²)` |
| Finding the first matching element | `for` with `break` or `findFirst` | Encounter order and whether matches appear early |
| Large set, heavy per-element CPU work, independent | Benchmark parallel stream/worker pool | Split cost, reduction, cores, and memory bandwidth |
| Contiguous numeric math in very hot loops | Primitive arrays, indexed loops, SoA; consider Vector API | Layout, SIMD, precision, aliasing, and throughput |
| Multi-GB files that cannot fit in RAM | Cursor/chunked reads; linear pipeline | Record sizes, stateful ops, memory limits, I/O |
| Removing from collection while traversing | `Iterator.remove` if supported, or build new collection | Immutability, ownership, order, concurrency |

Milestones like "one million" are **starting points for experiments**, not rigid rules for picking APIs. An operation taking 1 microsecond per element and an integer addition have very different resource profiles even at the same `N`. Always prioritize the system's actual workload.

## 18. Benchmarking with JMH: Designing Experiments for the Right Question

**JMH** (Java Microbenchmark Harness) mitigates common JVM microbenchmark pitfalls: JIT warm-up, multiple iterations, state isolation, preventing dead-code elimination, and collecting statistics. Below is **illustrative code** for a benchmark harness, not results from an executed run.

A JMH class can call the `LoopFormsDemo` methods from Section 6. It requires JMH dependencies and proper build configuration; this is **not** standalone code compilable with a plain JDK alone.

```java
import java.util.ArrayList;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class LoopFormsBenchmark {
    @Param({"128", "1000000"})
    public int size;

    private int[] primitive;
    private ArrayList<Integer> boxed;

    @Setup(Level.Trial)
    public void prepare() {
        primitive = new int[size];
        boxed = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            int value = (i % 13) - 6;
            primitive[i] = value;
            boxed.add(value);
        }
    }

    @Benchmark
    public long arrayDirect() {
        return LoopFormsDemo.sumArrayDirect(primitive);
    }

    @Benchmark
    public long arrayIntStream() {
        return LoopFormsDemo.sumArrayIntStream(primitive);
    }

    @Benchmark
    public long arrayListIndexed() {
        return LoopFormsDemo.sumListIndexed(boxed);
    }

    @Benchmark
    public long arrayListIterator() {
        return LoopFormsDemo.sumListIterator(boxed);
    }

    @Benchmark
    public long arrayListStream() {
        return LoopFormsDemo.sumListStream(boxed);
    }
}
```

In this harness, `@Benchmark` returns `long` so results are consumed; never log inside hot loops. `@Setup` builds data once per trial because we are measuring **computation over pre-existing data**, not array-to-list conversion cost. To measure the **full pipeline**, create a separate benchmark that includes conversion inside the timed work and label its scope clearly.

### Avoiding Unfair Comparisons and Misinterpretation

1. **Same source:** compare `arrayDirect` against `arrayIntStream`, and separately compare the three runs over `boxed`; do not mix the two groups into claims about traversal APIs.
2. **Scale and distribution:** vary `N` and filter pass ratios. The `-6..6` values in the example are cached by `Integer` on common JVMs; thus, this case is **not representative** of lists holding distinct large wrapper instances. Add realistic datasets when needed.
3. **Warm-up, forks, and environment:** report JDK version, CPU, GC, heap, thread count, JMH flags, and variance; run sufficient iterations instead of cherry-picking the fastest sample.
4. **Allocation/GC:** use JMH profilers or suitable tools to measure allocation rate; never infer "zero allocation" for Streams or iterators from call speed alone.
5. **Result consumption:** JMH consumes return values; in hand-rolled benchmarks, the compiler may eliminate work whose outputs go unused.
6. **Verify before timing:** all variants must return the exact same value without mutating inputs. If testing `parallelStream`, measure parallelism overhead separately and verify splittable sources.
7. **End-to-end cost:** if each request parses JSON, validates, indexes, filters, and serializes JSON, measure the full request alongside microbenchmarks of traversal.

Time units and statistical methodology must also be explicit. `ns/op` for scanning **128 elements** cannot be directly compared to `ns/op` for **1,000,000 elements** without stating work size; if computing `ns/element`, state which work is included and whether the pipeline actually processes every element or exits early.

## 19. Testing Correctness Before Optimizing

| Case | Expected Verification |
| --- | --- |
| Empty array/list | Sum equals `0L` |
| All negative elements | Sum equals `0L` |
| `0` and positive values | Includes `0`, sums positive values accurately |
| Multiple `Integer.MAX_VALUE` elements | `long` sum is exact; do not use `IntStream.sum()` when sum exceeds `int` |
| Same data in different order | Sum unchanged under overflow-safe integer addition |
| `null` input | Rejected per contract |
| List containing `null` element | Rejected or handled consistently per unified policy |
| Traversing `LinkedList` | Avoid full `get(i)` loop; use iterator or stream |
| `findFirst` on ordered source | Returns first matching element in encounter order |
| Already-terminated Stream | Never reuse consumed pipeline |
| Deleting while iterating | Use proper iterator/remove API or produce new collection |
| Parallel pipeline | No side effects on shared mutable collections |
| Multi-component SoA | Same index across columns must belong to same entity |
| Floating-point reduction outputs | Within committed tolerance/precision |

Compact check example using Section 6's class:

```java
int[] empty = {};
if (LoopFormsDemo.sumArrayDirect(empty) != 0L ||
    LoopFormsDemo.sumArrayIntStream(empty) != 0L) {
    throw new AssertionError("Wrong result on empty array");
}

int[] edge = {Integer.MAX_VALUE, Integer.MAX_VALUE, -3};
long expected = 2L * Integer.MAX_VALUE;
if (LoopFormsDemo.sumArrayDirect(edge) != expected ||
    LoopFormsDemo.sumArrayIntStream(edge) != expected) {
    throw new AssertionError("Sum must widen to long");
}
```

Property-based testing can generate random arrays and compare all variants over **the same converted dataset** while confirming inputs remain unmutated. For floating-point data, never use exact `==` when contracts allow order-dependent rounding tolerance. For parallel streams, additionally test empty inputs, small chunks, uneven splits, and order-sensitive operations.

## 20. Common Mistakes

1. **Comparing `int[] for` against `ArrayList<Integer>.stream()` and blaming Stream for all differences:** mixes data layout and boxing differences with traversal syntax.
2. **Using `get(i)` on `LinkedList` in loops:** can turn `O(N)` into `O(N²)`.
3. **Assuming enhanced `for` executes identically on arrays and `List`s:** arrays iterate by index, `Iterable`s by iterator.
4. **Assuming Streams always allocate intermediate collections:** operations like `filter/map` are generally lazy and fuse in one pipeline; `toList`, `sorted`, or stateful ops change retention.
5. **Assuming Streams never allocate:** pipelines, iterators, lambdas, and collectors can have overhead; JIT optimization is case-dependent.
6. **Using `Stream<Integer>` for all numeric math:** use `IntStream/LongStream/DoubleStream` to curb boxing.
7. **Forgetting `IntStream.sum()` returns `int`:** large sums can overflow.
8. **Using `parallelStream` merely because a set has many elements:** splitting, coordination, and bandwidth saturation can make it slower.
9. **Appending to a shared `ArrayList` from parallel `forEach`:** causes data races and corrupted state.
10. **Assuming `forEachOrdered` is free:** preserving order in parallel pipelines adds coordination cost.
11. **Treating `Stream` as a database cursor or I/O stream just from its name:** the source may already be loaded into RAM.
12. **Mutating the source while a pipeline runs:** lacks snapshot/synchronization contracts and invites undefined application behavior.
13. **Running a single-shot `System.nanoTime()` benchmark:** often measures JIT, GC, and OS scheduler instead of the operation.
14. **Counting Java statements and concluding SIMD was used:** JIT and CPU decide actual optimizations; inspect and measure.
15. **Switching to SoA while misaligning entity ID columns:** running faster with wrong answers is still broken; ownership and mapping outweigh speed.

## 21. Applied Exercises

A platform processes **12 million learning events** per day. Each event has `studentId`, `courseId`, `eventType`, `durationMs`, and `timestampMs`. Tasks:

- **A:** compute total non-negative `durationMs` for a validated batch.
- **B:** find the first event with `durationMs` exceeding a threshold in exact source order.
- **C:** aggregate statistics by `courseId` while bounding memory as record counts grow.
- **D:** compute identical numeric metrics across millions of events already converted into primitive arrays.

Perform the following:

1. Design the data contract and policies for `null`, negative values, overflow, and ordering. Explain why "first element" differs from addition, which can be reordered.
2. For task A, write **three versions**: indexed `for` loop on `long[]` or `int[]`, iterator on `List<Integer>`, and primitive stream. Separate measurements on **the same** structure from structure-conversion measurements.
3. For task B, compare `break`, `Iterator`, and `findFirst` for early exit; identify when `findAny` **fails to preserve** the first-in-order requirement.
4. For task C, use `groupingBy` or a loop with `Map<courseId, total>`. Explain how memory grows with **distinct key count**, and how hash partitioning or external aggregation helps when keys are numerous.
5. For task D, create a `durationMs[]` snapshot and aligned columns at the same index. Propose a benchmark of `for` vs. primitive stream on **the same arrays**, measuring snapshot prep cost, locality, allocation, and vectorization potential.
6. Propose testing `parallelStream` only for suitable computations: independent elements, no shared-state writes, and sufficient work per element. Discuss common-pool, core-count, bandwidth, and result-ordering impacts.
7. Build a JMH suite with at least three batch sizes (`128`, `100,000`, `1,000,000`), variants over identical data, correctness assertions, and GC/throughput metrics. List **unfair** comparisons to avoid.
8. Describe a scenario where Stream keeps code maintainable and sits off the hot path, so **replacing it with an indexed loop is unnecessary** despite tiny microbenchmark differences.

**Self-check:** only running the exact same algorithm over the exact same data isolates the effect of **traversal style**. If you simultaneously swap `ArrayList<Integer>` for `int[]`, remove boxing, enable parallelism, change traversal order, and change arithmetic rules, measurements no longer answer "for, Iterator, or Stream?". In data-oriented programming, **contracts, storage layout, and access patterns** matter more than syntax debates.

**Key takeaways:** direct loops give control over indexes, buffers, and hot numeric paths; `Iterator` expresses traversal independent of random access across diverse collections; `Stream` expresses clear transformation pipelines with optional early exit or parallelism under suitable conditions. None is fastest for every workload. Compare fairly on the same source, preserve correctness, and measure JIT, GC, locality, and full-pipeline costs before optimizing toward primitive arrays, batching, ECS, or SIMD.

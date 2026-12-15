# Primitive Spliterators and Avoiding Boxing in Java Stream

## 1. Why are Primitive Spliterators important?

`Spliterator` (splittable iterator) is an interface for **traversing and partitioning** a data source into smaller chunks for sequential or parallel processing. In Java, `Spliterator<T>` describes elements of type `T`; when `T` is a reference type like `String`, this traversal fits naturally. However, when the underlying data is `int[]`, `long[]`, or `double[]`, passing every value through boxed wrappers `Integer`, `Long`, or `Double` can introduce unnecessary **boxing/unboxing**.

Java supports three primitive specialization branches of `Spliterator`:

- **`Spliterator.OfInt`**: traverses `int` values with `IntConsumer`, backing `IntStream`.
- **`Spliterator.OfLong`**: traverses `long` values with `LongConsumer`, backing `LongStream`.
- **`Spliterator.OfDouble`**: traverses `double` values with `DoubleConsumer`, backing `DoubleStream`.

These APIs date from Java 8 and continue to work in modern JDKs. **Primitive Spliterators let pipelines receive elements as primitives**, reducing the need to allocate/convert wrappers along the data path. They do not automatically guarantee faster speed: the JIT can optimize away many boxing operations, and bottlenecks may lie in algorithms, memory, I/O, or result merging.

### 1.1. Same data, two paths

For an `int[]` source, the preferred path is typically:

```text
int[] → Spliterator.OfInt → IntStream → IntConsumer / IntUnaryOperator
      → sum(), average(), summaryStatistics(), ...
```

When forced through an object stream:

```text
int[] → boxing → Stream<Integer> → Function<Integer, ...>
      → may require unboxing during addition/arithmetic
```

Not every wrapper necessarily incurs a real heap allocation: `Integer` caches certain values and the JIT can eliminate temporary objects under suitable conditions. The guaranteed **API-level** benefit is eliminating *type-mandated* conversions and making arithmetic operations tailored to primitives straightforward to apply.

## 2. Structure of Primitive Spliterators

`Spliterator.OfInt` extends `Spliterator<Integer>` and `Spliterator.OfPrimitive<Integer, IntConsumer, Spliterator.OfInt>`, providing methods specialized for `int`. Similarly, `OfLong` and `OfDouble` use the corresponding primitive consumers.

| Capability | `OfInt` | `OfLong` | `OfDouble` |
| --- | --- | --- | --- |
| Traversed data | `int` | `long` | `double` |
| Specialized callback | `IntConsumer` | `LongConsumer` | `DoubleConsumer` |
| Step-by-step traversal | `tryAdvance(IntConsumer)` | `tryAdvance(LongConsumer)` | `tryAdvance(DoubleConsumer)` |
| Traverse remainder | `forEachRemaining(IntConsumer)` | `forEachRemaining(LongConsumer)` | `forEachRemaining(DoubleConsumer)` |
| Split source | `Spliterator.OfInt trySplit()` | `Spliterator.OfLong trySplit()` | `Spliterator.OfDouble trySplit()` |
| Create Stream | `StreamSupport.intStream(...)` | `StreamSupport.longStream(...)` | `StreamSupport.doubleStream(...)` |

Three common responsibilities of a custom implementation:

1. **`tryAdvance`**: if an element remains, pass exactly one value to the callback and return `true`; when exhausted, return `false`.
2. **`trySplit`**: if possible, split off an **untraversed** portion into a new spliterator while updating the original spliterator's range so no elements are duplicated or lost; if unsplittable, return `null`.
3. **`estimateSize`** and **`characteristics`**: report the remaining size and the characteristics the source actually satisfies.

An implementation should ensure both sequential traversal and multi-level splits preserve the exact multiset of elements and count. `trySplit()` does **not** have to split strictly in half on every source; balanced splitting is a performance goal, whereas avoiding duplicates/omissions is a correctness requirement.

### 2.1. Using the proper primitive overload of `tryAdvance`

`OfInt` has an overload accepting `IntConsumer`. To explicitly target the primitive API, you can write:

```java
Spliterator.OfInt spliterator =
    java.util.Spliterators.spliterator(new int[] {7, 8},
        Spliterator.ORDERED);
spliterator.tryAdvance((java.util.function.IntConsumer) value ->
    System.out.println(value));  // 7
```

This is a snippet requiring `import java.util.Spliterator`, or using fully qualified class names as above. `IntConsumer.accept(int)` receives a **raw `int` directly**.

Because `OfInt` is also a `Spliterator<Integer>`, it inherits `tryAdvance(Consumer<? super Integer>)`. Per the JDK specification, this bridge can adapt a `Consumer<Integer>` by **boxing the `int` value**. When implementing your own, override `tryAdvance(IntConsumer)` (and possibly `forEachRemaining(IntConsumer)`); when calling, choose the primitive callback if you want to avoid that boxing bridge.

Short example showing the two dispatch paths:

```java
IntConsumer primitiveAction = (int value) -> System.out.println(value);
Consumer<Integer> objectAction = (Integer value) -> System.out.println(value);

// The two lines below use two separate spliterators because each is consumed.
Spliterator.OfInt primitive = Spliterators.spliterator(new int[] {3},
    Spliterator.ORDERED);
primitive.tryAdvance(primitiveAction);

Spliterator.OfInt boxedBridge = Spliterators.spliterator(new int[] {3},
    Spliterator.ORDERED);
boxedBridge.tryAdvance(objectAction);
```

`IntConsumer` and `Consumer<Integer>` differ in type contracts, even though both calls print `3`. These snippets require `import java.util.*` and `import java.util.function.*`; a standalone runnable example is in section 6.

## 3. Using built-in Primitive Spliterators instead of writing your own

Most application code does not need to implement spliterators manually: `IntStream`, `LongStream`, `DoubleStream`, arrays, and `Spliterators` utilities already provide primitive pathways.

### 3.1. Primitive arrays and numeric ranges

```java
int[] values = {2, 3, 4, 5};

int sum = Arrays.stream(values).sum();              // 14
int evenSum = Arrays.stream(values)
    .filter(n -> n % 2 == 0)
    .sum();                                          // 6

int rangeSum = IntStream.rangeClosed(1, 4).sum();    // 10
long largeRangeSum = LongStream.rangeClosed(1, 4)
    .sum();                                          // 10L
```

`Arrays.stream(int[])` returns an `IntStream`; `IntStream.range` and `rangeClosed` create integer sources with known bounds. These sources are well suited for range splitting, though whether parallel execution is faster still depends on per-element work.

### 3.2. `Spliterators.spliterator` for primitive arrays

```java
int[] values = {2, 3, 4, 5};

Spliterator.OfInt cursor =
    Spliterators.spliterator(values, Spliterator.ORDERED);

int sum = StreamSupport.intStream(cursor, false).sum(); // 14
```

`Spliterators.spliterator(int[], int additionalCharacteristics)` returns a `Spliterator.OfInt`. Alongside valid passed characteristics, it carries sizing characteristics matching an array source. `StreamSupport.intStream(cursor, false)` creates a sequential `IntStream`; pass `true` to create a parallel stream.

**Each spliterator/stream should only be used for a single pass**. After calling `sum()`, recreate the spliterator if another aggregation is needed. When data is a normal array and custom splitting is unnecessary, `Arrays.stream(values)` is easier to read.

### 3.3. Using other primitive streams

```java
long[] counters = {5L, 7L, 9L};
double[] rates = {1.5, 2.5};

long totalCount = Arrays.stream(counters).sum();          // 21L
double average = Arrays.stream(rates).average()
    .orElse(Double.NaN);                                  // 2.0

Spliterator.OfLong longSource =
    Spliterators.spliterator(counters, Spliterator.ORDERED);
Spliterator.OfDouble doubleSource =
    Spliterators.spliterator(rates, Spliterator.ORDERED);

long fromLongSource =
    StreamSupport.longStream(longSource, false).sum();     // 21L
double fromDoubleSource =
    StreamSupport.doubleStream(doubleSource, false).sum(); // 4.0
```

`IntStream`, `LongStream`, and `DoubleStream` all provide `sum`, `average`, `summaryStatistics`, and related operations. `average()` returns `OptionalDouble` to handle empty datasets rather than always returning a valid `double`.

## 4. When do boxing and unboxing occur?

**Boxing** converts a primitive into a wrapper object: `int → Integer`. **Unboxing** extracts the primitive back: `Integer → int`. In the Stream API, type conversions frequently occur when crossing boundaries between `Stream<Integer>` and `IntStream`.

### 4.1. Comparing two pipelines side by side

```java
int[] numbers = {1, 2, 3, 4};

// Primitive path from source through addition.
int primitiveSum = Arrays.stream(numbers)
    .map(value -> value * 2)
    .sum(); // 20

// boxed() intentionally converts from IntStream to Stream<Integer>.
List<Integer> boxedValues = Arrays.stream(numbers)
    .boxed()
    .collect(Collectors.toList()); // [1, 2, 3, 4]

// mapToInt() converts Integer values to int at the boundary.
int fromBoxedList = boxedValues.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 10
```

Snippets in this section require appropriate imports (`Arrays`, `List`, `Collectors`). Use `.boxed()` when **object results are needed**, such as an API taking `List<Integer>`, not as an intermediate conversion before continuing arithmetic.

### 4.2. `mapToInt` does not eliminate boxing already present in the source

Given a pre-existing `List<Integer>`:

```java
List<Integer> values = Arrays.asList(1, 2, 3, 4);
int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 10
```

This allows **stages after `mapToInt`** to process `int`, yet elements inside `List<Integer>` remain wrapper objects. It does not convert `List<Integer>` into an `int[]` or reduce the memory footprint of the existing source.

For lists of business records, the input is naturally objects: `stream().mapToInt(Order::quantity).sum()` is a clear choice. Do not replace all object models with primitive arrays if doing so obscures the data model.

### 4.3. Practical cost and limits of optimization

- Boxing/unboxing can add type conversions, intermediate objects, and GC pressure, **though** the JIT may optimize some cases; actual allocations should be measured with a profiler/benchmark.
- Generics in Java use reference types, so `List<int>` is invalid; `List<Integer>` requires wrappers. When simply performing arithmetic or passing large volumes of primitive data, `int[]` / `IntStream` is usually a sensible starting point.
- `IntStream.sum()` uses `int` and **can overflow** per Java integer rules; if sums may grow large, use `LongStream` or convert via `mapToLong`; if overflow detection is needed, use `Math.addExact` appropriately.
- `DoubleStream` avoids `Double` boxing yet still incurs floating-point representation error; monetary calculations should not use `double` merely because a primitive specialization exists.
- `Stream<Integer>` is not deprecated; whenever objects or generic structures are needed, using it is completely valid. Optimization makes sense when matched to data types and measurements.

## 5. Characteristics affecting splitting

`Spliterator.characteristics()` returns a bitmask representing a **source contract**, not an “optimization hint at any cost”.

| Flag | Meaning | When to declare |
| --- | --- | --- |
| `ORDERED` | Has a meaningful encounter order | Source is an ordered sequence, e.g., indexed array. |
| `SIZED` | Remaining element count matches specification under proper conditions | Exact `fence - index` is known with no structural source edits. |
| `SUBSIZED` | Spliterators split from the source also have `SIZED`, `SUBSIZED` | Splits into ranges whose element counts are each known exactly. |
| `NONNULL` | Every element is non-`null` | Primitive specializations always yield primitive values. |
| `IMMUTABLE` | Source cannot be modified per the spliterator contract | Do not set merely because reading from an `int[]` that other code might mutate. |
| `CONCURRENT` | Allows safe concurrent source edits under a dedicated contract | Do not set for ordinary arrays and manual readers. |
| `DISTINCT` | Elements are distinct per specification | Do not set if duplicate numbers may occur. |
| `SORTED` | Elements follow a comparator or natural sort order | Set only when genuinely sorted; if `SORTED`, `getComparator` must obey the contract. |

For an `int[]` that may hold duplicate numbers, never attach `DISTINCT`. An unsorted array must not carry `SORTED`. Wrong flags can cause pipelines to skip operations or make invalid optimizations, yielding wrong answers.

### 5.1. `estimateSize()` and `trySplit()` must be consistent

Suppose eight elements remain; splitting into two four-element slices should satisfy:

```text
Before split: estimateSize = 8
After split:
  split-off part: estimateSize = 4
  remaining part: estimateSize = 4

The two parts are disjoint; together they cover all 8 elements.
```

If `SIZED` and `SUBSIZED` are declared, estimated counts must comply with the corresponding contracts. Never mark `SIZED` on an infinite generator or a source whose exact size is unknown. This affects both **correctness** and parallel work splitting.

### 5.2. Are `Spliterator` instances thread-safe?

`Spliterator` is generally **not required to be thread-safe**. In a proper parallel algorithm, each child spliterator is handed off for independent traversal; never let two threads call `tryAdvance`/`trySplit` concurrently on **the same object** arbitrarily.

With primitive arrays, also avoid modifying array contents while a stream is reading, since concurrent updates can make observed data undefined. `OfInt` does not automatically shield an array from mutation; if data must be truly immutable for a pass, take sole ownership or copy an appropriate snapshot before processing.

## 6. Complete example: writing a `Spliterator.OfInt` for an `int[]` slice

When data comes from a custom source, you need control over traversal/splitting, or you want to understand the mechanics, you can implement `Spliterator.OfInt`. The example below wraps an `int[]` array and splits by **index range [index, fence)**.

For ordinary arrays, production code should prefer `Arrays.stream(array)` or `Spliterators.spliterator(array, ...)`; the hand-written version demonstrates three guarantees: **no boxing during primitive traversal, no dropped/duplicated elements on split, and honest characteristics**.

Save the complete program to **PrimitiveSpliteratorDemo.java** (Java 8 API, compiles/runs on JDK 17+):

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.function.IntConsumer;
import java.util.stream.StreamSupport;

public class PrimitiveSpliteratorDemo {
    static final class IntArraySlice implements Spliterator.OfInt {
        private final int[] data;
        private int index;
        private final int fence;

        IntArraySlice(int[] data, int index, int fence) {
            this.data = Objects.requireNonNull(data, "data");
            if (index < 0 || index > fence || fence > data.length) {
                throw new IndexOutOfBoundsException("Invalid slice");
            }
            this.index = index;
            this.fence = fence;
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action, "action");
            if (index >= fence) {
                return false;
            }
            action.accept(data[index++]);
            return true;
        }

        @Override
        public void forEachRemaining(IntConsumer action) {
            Objects.requireNonNull(action, "action");
            while (index < fence) {
                action.accept(data[index++]);
            }
        }

        @Override
        public Spliterator.OfInt trySplit() {
            int lo = index;
            int mid = lo + ((fence - lo) >>> 1);
            if (mid <= lo) {
                return null;
            }
            index = mid;
            return new IntArraySlice(data, lo, mid);
        }

        @Override
        public long estimateSize() {
            return fence - index;
        }

        @Override
        public int characteristics() {
            return Spliterator.ORDERED
                | Spliterator.SIZED
                | Spliterator.SUBSIZED
                | Spliterator.NONNULL;
        }
    }

    public static void main(String[] args) {
        int[] values = {1, 2, 3, 4, 5, 6, 7, 8};

        Spliterator.OfInt right =
            new IntArraySlice(values, 0, values.length);
        System.out.println("Source SIZED: "
            + right.hasCharacteristics(Spliterator.SIZED));
        System.out.println("Source SUBSIZED: "
            + right.hasCharacteristics(Spliterator.SUBSIZED));

        Spliterator.OfInt left = right.trySplit();
        System.out.println("Left half length: " + left.estimateSize());
        System.out.println("Right half length: " + right.estimateSize());

        int leftSum = StreamSupport.intStream(left, false).sum();
        int rightSum = StreamSupport.intStream(right, false).sum();
        System.out.println("Sum of both halves: " + leftSum
            + " + " + rightSum + " = " + (leftSum + rightSum));

        int squaredEvens = StreamSupport.intStream(
                new IntArraySlice(values, 0, values.length), true)
            .filter(value -> value % 2 == 0)
            .map(value -> value * value)
            .sum();
        System.out.println("Sum of squared evens: " + squaredEvens);

        int arraySum = Arrays.stream(values).sum();
        System.out.println("Arrays.stream(int[]) sum: " + arraySum);

        int fromBoxed = Arrays.asList(1, 2, 3, 4, 5, 6, 7, 8)
            .stream()
            .mapToInt(Integer::intValue)
            .sum();
        System.out.println("List<Integer> -> mapToInt: " + fromBoxed);

        Spliterator.OfInt builtIn =
            Spliterators.spliterator(values, Spliterator.ORDERED);
        int utilitySum = StreamSupport.intStream(builtIn, false).sum();
        System.out.println("Spliterators.spliterator: " + utilitySum);
    }
}
```

In the directory containing the file, run:

```bash
javac -encoding UTF-8 PrimitiveSpliteratorDemo.java
java PrimitiveSpliteratorDemo
```

**Expected stdout (independent of runtime timing):**

```text
Source SIZED: true
Source SUBSIZED: true
Left half length: 4
Right half length: 4
Sum of both halves: 10 + 26 = 36
Sum of squared evens: 120
Arrays.stream(int[]) sum: 36
List<Integer> -> mapToInt: 36
Spliterators.spliterator: 36
```

### 6.1. Why does every part work correctly?

1. **`tryAdvance(IntConsumer)`** passes `data[index]` directly to the callback, then advances `index`. `forEachRemaining(IntConsumer)` sequentially processes the remainder without converting to `Integer`.
2. **`trySplit()`** splits `[0,8)` into `[0,4)` and `[4,8)`. Their indices never overlap, since the left half's `fence` is `mid` and the right half's `index` becomes `mid`. If fewer than two elements remain, it returns `null`.
3. **`estimateSize()`** returns exact `fence - index` for each slice; thus `SIZED` and `SUBSIZED` are valid characteristics. `ORDERED` is index order, and `NONNULL` holds because primitives cannot be `null`.
4. **Do not set `IMMUTABLE`** since `int[]` can be mutated externally. Do not set `SORTED` or `DISTINCT` since the class does not enforce those properties for arbitrary inputs.
5. The two branches produced by splitting are consumed independently; the left sum is `1+2+3+4 = 10` and the right sum is `5+6+7+8 = 26`. Each stream runs a terminal operation only once.
6. The parallel pipeline `StreamSupport.intStream(..., true)` stays on the primitive path; `filter` drops odd numbers, `map` squares even numbers `2,4,6,8`, and `sum` produces `4+16+36+64 = 120`. The example checks **correctness**, not whether parallel is faster.
7. `Arrays.stream(values)` and `Spliterators.spliterator(values, ...)` are ready-made options for arrays. The `Arrays.asList(...)` source already holds wrappers initially, so `mapToInt` only removes conversions in downstream stages.

## 7. Upholding the contract when writing custom primitive spliterators

### 7.1. Dropping or duplicating elements when splitting

Suppose a source covers `[0,100)`. If `trySplit` returns a new spliterator for `[0,50)` **without updating the original spliterator** still at `[0,100)`, the first elements are traversed twice. If instead the original is updated to `[51,100)`, element `50` is dropped.

The correct approach in the example:

```java
int lo = index;
int mid = lo + ((fence - lo) >>> 1);
if (mid <= lo) {
    return null;
}
index = mid;
return new IntArraySlice(data, lo, mid);
```

This is a snippet inside `IntArraySlice.trySplit()`, not a standalone program.

### 7.2. Reporting inaccurate characteristics

If a source filters or generates an indeterminate count yet declares `SIZED` with the original unfiltered count, size-based optimizations may misbehave. If a source contains duplicate elements yet declares `DISTINCT`, downstream stages may skip a `distinct()` step that ought to run.

Treat `characteristics` as **promises**; only set flags guaranteed across all valid states of the implementation. For mutable sources or external iterators, binding, thread safety, and interference checks require dedicated design.

### 7.3. Using wrapper-typed callbacks unnecessarily

`IntConsumer` is designed for `int`. Processing through `Consumer<Integer>` everywhere allows bridging to create wrappers. For arithmetic or statistical callbacks, prefer `IntConsumer` and `IntStream`. Only use `boxed()` or generic collectors when the output requires objects.

### 7.4. Letting multiple threads touch the same instance

A primitive spliterator is **not synonymous with thread-safe**. `parallelStream()` works by splitting and delegating portions of the source; it does not permit calling `tryAdvance` concurrently on a single custom instance unless that instance explicitly supports synchronization. Never send the same `IntArraySlice` to multiple threads incrementing `index` without coordination.

## 8. Avoiding boxing during processing and aggregation

Once you have an `IntStream`, keep the pipeline primitive all the way to the terminal operation when doing numeric work:

| Need | Primitive API | Type benefit |
| --- | --- | --- |
| Filter numbers | `IntStream.filter(IntPredicate)` | `int` passed to predicate |
| Transform numbers | `IntStream.map(IntUnaryOperator)` | `int` in and out |
| Convert to long | `IntStream.mapToLong(IntToLongFunction)` | `int → long` without wrappers |
| Sum | `IntStream.sum()` | Returns `int` |
| Count | `IntStream.count()` | Returns `long` |
| Max/min | `IntStream.max()/min()` | Returns `OptionalInt` |
| Average | `IntStream.average()` | Returns `OptionalDouble` |
| Statistics | `IntStream.summaryStatistics()` | Returns `IntSummaryStatistics` |
| Collect into generic objects | `IntStream.boxed()` then `collect(...)` | Boxing only at the object boundary |

### 8.1. Using `IntStream.collect` to accumulate into objects deliberately

`IntStream` has an overload `collect(Supplier<R>, ObjIntConsumer<R>, BiConsumer<R,R>)`. The `ObjIntConsumer` callback accepts an **accumulator object** and an **`int` value**, avoiding boxing every element when calling the accumulator:

```java
int[] numbers = {2, 4, 6};
int[] total = Arrays.stream(numbers).collect(
    () -> new int[1],
    (accumulator, number) -> accumulator[0] += number,
    (left, right) -> left[0] += right[0]
);
// total[0] == 12
```

This is a complete snippet in a context with `import java.util.Arrays;`. `int[1]` provides a fresh container per branch, and the combiner adds sums on merge; the example merely illustrates a primitive accumulator, whereas plain summation is clearer with `sum()`. Never supply the same shared `total` array from the supplier across branches.

### 8.2. Choosing the right data types

- **Sums risking `int` overflow:** switch to `long` via `mapToLong` if `long` range suffices; widening alone does not prevent `long` overflow.
- **Monetary calculations:** use `BigDecimal` when exact decimal rules are required, even though it requires objects. “Avoiding boxing” never outranks **business correctness**.
- **Business data as objects:** `orders.stream().mapToLong(Order::amountInCents).sum()` keeps objects at the source while using primitives for numeric aggregation.
- **Output needing objects:** `boxed()` is a valid conversion, e.g., needing `List<Integer>` for an API; at that boundary, end-to-end zero-boxing no longer applies.
- **Mutable containers:** do not use `reduce` mutating a single shared `ArrayList`; use `collect` per contract.

## 9. Performance: primitive does not automatically mean fast

Three separate factors need evaluation:

1. **Boxing/unboxing cost:** adds type conversions and can increase allocation/GC when pipelines allocate many wrappers.
2. **Splitting cost:** cheaper and better-balanced `trySplit` gives parallelism a better chance; a primitive spliterator can still split poorly if backed by a sequential iterator.
3. **Processing and merging cost:** if an operation merely sums a few dozen numbers, runtime is too short to amortize parallel overhead.

For instance, `Arrays.stream(intArray).parallel().sum()` can still be slower than `Arrays.stream(intArray).sum()` on small inputs or lightweight workloads, even though both are primitive. Only enable parallelism when it benefits the specific problem.

### 9.1. Measuring with proper methodology

When optimization is genuinely needed, compare pipelines on representative datasets:

- Use identical input data and verify **identical results**.
- Warm up the JVM, run multiple iterations, and measure throughput or latency; never draw conclusions from one `System.nanoTime()` call.
- For microbenchmarks, use **JMH** with warmup, forks, measurement iterations, and dead-code elimination prevention.
- Observe allocation rate, GC, CPU, and contention rather than only wall-clock time.
- Do not swap arrays/collectors to “speed up” when the real bottleneck is data loading, networking, or other business logic.

Note that `parallel` is not designed as a concurrency limiter for I/O tasks. Primitive specialization primarily addresses **primitive data representation and primitive callbacks**, not every performance issue universally.

## 10. Practical decision table

| Situation | Appropriate approach |
| --- | --- |
| Already have `int[]` and only need sum/filter/stats | `Arrays.stream(int[])` with `IntStream` |
| Generate sequential integers over a range | `IntStream.range/rangeClosed` |
| Need a Stream from a custom primitive source | Implement `Spliterator.OfInt` when needed; use `StreamSupport.intStream` |
| Already have `long[]`, `double[]` | `LongStream`, `DoubleStream` or `Spliterator.OfLong/OfDouble` |
| Already have `List<Integer>` and need numeric math | `list.stream().mapToInt(Integer::intValue)` |
| Need `List<Integer>` output | `IntStream.boxed().collect(Collectors.toList())` or suitable object approach |
| Need average/count on primitives | `average()`, `count()`, `summaryStatistics()` |
| Want parallel execution | First ensure valid `trySplit`, splittable data, sufficient per-item work; then benchmark |
| Object source containing numeric fields | Keep object model, switch to primitive at `mapToInt/Long/Double` as needed |
| Mutable or concurrently updated source | Own a snapshot or design proper binding/interference checks; do not falsely declare `IMMUTABLE/CONCURRENT` |

## 11. Self-check and common mistakes

**Question 1:** Why does `Spliterator.OfInt` still extend `Spliterator<Integer>` yet manage to avoid boxing?

**Answer:** It provides specialized `tryAdvance(IntConsumer)`, `forEachRemaining(IntConsumer)`, and `trySplit()`. `IntConsumer.accept(int)` takes a primitive; boxing only becomes a factor when going through `Consumer<Integer>` callbacks or object APIs.

**Question 2:** Given `int[] {1,2,3,4}`, after `trySplit()` the left part gets `[1,2]` and the right part gets `[3,4]`. What must the two `sum` results be?

**Answer:** `3` and `7`, combining to `10`. If the total differs from the source sum, check for gaps or overlapping index ranges during splitting.

**Question 3:** If you already have a `List<Integer>`, does calling `mapToInt` convert the source into a primitive array?

**Answer:** No. It converts each `Integer` to `int` for downstream pipeline stages; the source wrappers remain in place.

**Question 4:** Should you mark `IMMUTABLE` on a spliterator reading from an `int[]` if the spliterator's own methods never modify elements?

**Answer:** Not automatically. The array contents can be mutated from outside; only use `IMMUTABLE` when the source genuinely fulfills the contract.

**Question 5:** When should you write a custom `OfInt` instead of using `Arrays.stream`?

**Answer:** When you need a custom primitive source or specialized splitting strategy that built-in APIs do not provide, and you can uphold all range, characteristic, and source-mutation rules.

**Question 6:** If switching to `IntStream` still leaves code slow, is it certain that boxing wasn't the issue (or that nothing else matters)?

**Answer:** No. Profile/benchmark to locate actual costs; the bottleneck may be algorithm complexity, memory, I/O, splitting, or aggregation.

**Mistakes to avoid:**

- Calling `boxed()` automatically just to keep doing integer `map`/`filter`.
- Assuming every `Integer` always triggers a fresh heap allocation.
- Declaring inaccurate `SIZED`, `SUBSIZED`, `SORTED`, `DISTINCT`, or `IMMUTABLE` flags.
- Returning two child spliterators that overlap or drop elements.
- Using a single spliterator concurrently across multiple threads.
- Reusing a stream after a terminal operation.
- Confusing “called `parallel()`” with “guaranteed faster”.
- Ignoring integer overflow, floating-point rounding, and business correctness while optimizing.

## 12. Official API documentation (actively maintained)

The interfaces below are part of the Java Stream/Spliterator API since Java 8 and continue to be supported in modern JDKs:

- [`Spliterator.OfInt` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.OfInt.html): primitive overloads, callback bridge, and traversal behavior.
- [`Spliterator` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html): `trySplit`, `estimateSize`, characteristics, and thread-safety constraints.
- [`Spliterators` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterators.html): factory methods for creating `OfInt/OfLong/OfDouble` from primitive arrays/iterators.
- [`StreamSupport` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html): creating `IntStream`, `LongStream`, and `DoubleStream` from primitive spliterators.
- [`IntStream` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html): `map`, `mapToLong`, `boxed`, `summaryStatistics`, `collect`.
- [JMH — OpenJDK Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): methodology for microbenchmarking.
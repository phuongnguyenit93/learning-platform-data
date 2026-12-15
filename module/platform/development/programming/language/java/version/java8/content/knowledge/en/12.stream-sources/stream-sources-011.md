# StreamSupport and Custom Stream Sources in Java

`java.util.stream.StreamSupport` bridges **traversable data sources** and the **Stream API**. When you already have a `Collection` or an array, you should normally call `collection.stream()` or `Arrays.stream(array)`. When data comes from a custom structure, a finite generator, a specialized iterator, or a source that can split into independent chunks, `StreamSupport` and `Spliterator` let you declare how elements are fetched, ordered, sized, and split to leverage operators like `map`, `filter`, `reduce`, and `collect`.

**Focus of this lesson:** knowing **when a custom source is needed**, implementing `Spliterator` per contract, avoiding wrong characteristic flags, understanding the difference between creating a stream and actually reading data, controlling resources, and evaluating parallel streams. These APIs have existed since Java 8 and remain relevant on modern JDKs. The complete example runs on **Java 17+** with no external libraries.

## 1. What Problem Does StreamSupport Solve?

Suppose an application produces data by rule, or a source can only yield records sequentially one at a time. You want to process it via a pipeline:

```java
long count = sourceStream
        .filter(item -> item.isActive())
        .count();
```

This is **conceptual code**, where `sourceStream` and `item` are application constructs rather than a standalone program. The question is not `filter` or `count`: **how do you create a genuine Stream source** from data that is not a standard Collection?

Layers involved:

```text
Business source
   |
   | describes traversal, splitting, sizing, ordering
   v
Spliterator<T> or Spliterator.OfInt/OfLong/OfDouble
   |
   | StreamSupport.stream(...) / intStream(...), ...
   v
Stream pipeline: filter -> map -> distinct -> ...
   |
   v
Terminal operation: toList / sum / count / reduce / ...
```

`StreamSupport` **is not** a data store and does not automatically make a custom source thread-safe. It builds a stream from `Spliterator`'s traversal contract. Correctness, ordering, and pipeline safety depend directly on that contract.

### When StreamSupport Is Unnecessary

If a simpler standard API already exists, prefer it:

| Source | Usually suitable approach | Why |
| --- | --- | --- |
| `List<T>`, `Set<T>` | `collection.stream()` | Collection already supplies a spliterator |
| Object array or `int[]`/`long[]`/`double[]` | `Arrays.stream(array)` | Exact overload, minimal code |
| Finite integer sequence | `IntStream.range(start,end)` | JDK already optimizes index-based sources |
| A few fixed values | `Stream.of(a,b,c)` | Clear, no adapter needed |
| Generator-driven source | `Stream.generate(supplier)` or `Stream.iterate(...)` | Fits when matching semantics |
| Text file line-by-line | `Files.lines(path)` in try-with-resources | JDK manages line source and resource |
| `Iterator<T>` from legacy API | `Spliterators.spliteratorUnknownSize(...)` + `StreamSupport.stream(...)` | Official adapter exists |
| Custom-characteristic, splittable generator | Custom `Spliterator` + `StreamSupport` | Only when traversal control is genuinely needed |

**Do not write a `Spliterator` just to turn a `List` into a stream.** Every custom implementation must satisfy subtle invariants on `tryAdvance`, `trySplit`, and characteristics; using standard JDK implementations whenever possible reduces bug risk.

## 2. Core Overloads of StreamSupport

There are two source groups: **reference streams** and **primitive streams**.

### Creating `Stream<T>` from `Spliterator<T>`

```java
static <T> Stream<T> stream(
        Spliterator<T> spliterator,
        boolean parallel)
```

This is an **abbreviated API signature for explanation**, not a method learners declare themselves. Parameter `parallel` is `false` for a sequential pipeline and `true` for a parallel pipeline.

Example:

```java
List<String> words = List.of("alpha", "beta", "gamma");

Stream<String> stream = StreamSupport.stream(
        words.spliterator(), false);

List<String> upper = stream.map(String::toUpperCase).toList();
System.out.println(upper); // [ALPHA, BETA, GAMMA]
```

This is an **illustrative snippet** requiring imports `java.util.List`, `java.util.stream.Stream`, and `StreamSupport`. `List.spliterator()` already exists so the example only explains the mechanism; in practice, `words.stream()` is shorter and easier to read.

### Creating a Stream via `Supplier<Spliterator<T>>`

```java
static <T> Stream<T> stream(
        Supplier<? extends Spliterator<T>> supplier,
        int characteristics,
        boolean parallel)
```

This is also an **abbreviated API signature**. Important difference: `supplier` is invoked **at most once**, and only **after the terminal operation starts**. This defers acquiring the source/snapshot/reader until the stream is actually consumed.

Parameter `characteristics` must accurately match the characteristics reported by the spliterator returned by `supplier`. Declaring inaccurate flags can lead to undefined behavior per contract. Do not specify `SIZED` just because "there will probably be a few elements," or `IMMUTABLE` if the source can mutate.

### Overloads for Primitive Streams

```java
IntStream ints = StreamSupport.intStream(
        intSpliterator, false);

LongStream longs = StreamSupport.longStream(
        longSpliterator, false);

DoubleStream doubles = StreamSupport.doubleStream(
        doubleSpliterator, false);
```

These are illustrative snippets where `intSpliterator`, `longSpliterator`, and `doubleSpliterator` must be defined. Each group also has overloads taking a supplier and characteristics. Source types must match: `Spliterator.OfInt`, `OfLong`, or `OfDouble`.

There is no `StreamSupport.byteStream(...)` or `StreamSupport.booleanStream(...)` in the standard library. When data is represented as `byte`/`short`/`char`, usually use `IntStream` or an object source depending on semantics.

## 3. How Does Spliterator Differ from Iterator?

`Iterator<T>` primarily answers "get the next element" via `hasNext()` and `next()`. `Spliterator<T>` additionally describes **splitting the source** into sub-parts for processing, estimating remaining element counts, and reporting characteristics.

Key methods:

| Method | Role |
| --- | --- |
| `tryAdvance(Consumer<? super T>)` | If an element remains: passes one element to action and returns `true`; returns `false` when exhausted |
| `forEachRemaining(Consumer<? super T>)` | Traverses remaining elements; the interface provides a default implementation |
| `trySplit()` | Splits off a portion of work into a new spliterator, or returns `null` if unsplittable |
| `estimateSize()` | Estimates remaining element count as a `long` |
| `characteristics()` | Bit mask describing ORDERED, SIZED, DISTINCT, etc. |
| `hasCharacteristics(mask)` | Checks whether all characteristics in mask are present |
| `getExactSizeIfKnown()` | Returns exact size when `SIZED` is reported, otherwise `-1` |
| `getComparator()` | Comparator when spliterator is `SORTED`; typically throws if not SORTED |

A spliterator may **not support splitting**. `trySplit() == null` is valid: it simply means no work can be split off at that point. However, a hard-to-split source can prevent `parallelStream` from achieving expected gains.

### Why Is the Method Named "tryAdvance"?

`tryAdvance` both checks whether **an element remains** and hands the next element to `Consumer`. It must return:

- `true` **only when** the consumer was invoked with an element;
- `false` when elements are exhausted without invoking the consumer.

A broken spliterator might return `true` forever without emitting elements, loop infinitely, or drop/duplicate elements during splits. Those bugs propagate to every terminal operation — `count`, `toArray`, `findFirst`, and parallel execution alike.

## 4. How `trySplit()` Works

A spliterator can track a half-open index range `[cursor, fence)`. When splitting, it returns **a new spliterator holding the first part** while keeping the remainder itself:

```text
Initially: [0, 8)

trySplit()
    return [0, 4)
    this   [4, 8)

Split further:
    [0, 2), [2, 4), [4, 6), [6, 8)
```

For an ordered source, the returned spliterator must be a **strict prefix** of the remaining elements; the current instance retains the suffix. Never split by letting two spliterators read the **same index** or increment an **unsynchronized shared cursor**.

### Three Key Invariants

1. **No lost elements:** every original element belongs to exactly one branch after splitting.
2. **No duplicated elements:** two spliterators after a split have non-overlapping spans.
3. **Meaningful ordering:** if `ORDERED` is reported, split branches must honor encounter order; split returns a prefix per contract.

These properties should be tested by splitting repeatedly and collecting/traversing, not just testing sequential `tryAdvance`.

## 5. Characteristics Must Reflect Reality

`Spliterator.characteristics()` returns a bit mask of flags. These flags let the Stream API perform optimizations while creating **commitments that can affect results**. Lying about flags is more dangerous than missing an optimization.

| Flag | Practical meaning |
| --- | --- |
| `ORDERED` | A defined encounter order exists |
| `DISTINCT` | No two elements are equal per `equals` |
| `SORTED` | Encounter order follows a comparator or natural order |
| `SIZED` | `estimateSize()` is exact for the current spliterator range when observed per contract |
| `SUBSIZED` | Every spliterator produced by `trySplit` is also `SIZED` and `SUBSIZED` |
| `NONNULL` | No null elements exist |
| `IMMUTABLE` | Source structure cannot be mutated during traversal per contract |
| `CONCURRENT` | Source safely supports concurrent structural modifications under its own semantics |
| `SORTED` with comparator | `getComparator()` must match; for natural order, it can return `null` |

The rows above summarize the flags. Understand **the exact preconditions of each flag** before declaring it.

### ORDERED: Not "Already Sorted"

A source yielding `[9,1,7]` is still `ORDERED` if `9 → 1 → 7` is a well-defined encounter order. `SORTED` is a stronger commitment: elements appear in comparator/natural order.

Reporting `SORTED` on `[9,1,7]` is wrong even if the pipeline calls `sorted()` downstream. Flags describe the **initial spliterator**, not your desired output.

### SIZED and SUBSIZED: Be Careful with Filtering

If a source is a fixed list with `n` unvisited elements, it can report exact `estimateSize()==n`. However, a source iterating records and filtering out non-matching records **inside `tryAdvance`** usually does not know the final output count, so it must not report `SIZED` based solely on raw input record count.

`SUBSIZED` is a commitment for **all child splits**, not just the root. If `estimateSize()` becomes inaccurate after a split, omit this flag.

### IMMUTABLE and CONCURRENT Are Not Synonyms

- `IMMUTABLE`: the source cannot change structure during traversal, such as a number generator from fixed bounds without mutable backing storage.
- `CONCURRENT`: the source is designed for concurrent structural modifications while traversal preserves well-defined semantics, like some concurrent collection spliterators.

An object/primitive array **can have elements overwritten**; do not declare `IMMUTABLE` on a custom source reading an array mutated by other threads just because the array length is fixed. Never use `CONCURRENT` to paper over data races in custom code.

### DISTINCT and SORTED Must Never Be Guessed

An iterator returning random values may *happen* to have no duplicates on one run, which does not guarantee `DISTINCT` across traversals. If a spliterator declares `DISTINCT`, optimizations in `distinct()` may rely on that guarantee. If `SORTED` is falsely claimed, `sorted()` may be elided unexpectedly.

**Practical rule:** start with **only flags proven true**, adding more only after invariants and tests back them up.

## 6. Converting an Iterator to a Stream via Spliterators

When you have an `Iterator<T>` and do not need a custom-designed spliterator, use the official adapter:

```java
Iterator<String> iterator =
        List.of("red", "green", "blue").iterator();

Spliterator<String> spliterator =
        Spliterators.spliteratorUnknownSize(
                iterator,
                Spliterator.ORDERED | Spliterator.NONNULL);

Stream<String> stream =
        StreamSupport.stream(spliterator, false);

List<Integer> lengths =
        stream.map(String::length).toList();

System.out.println(lengths); // [3, 5, 4]
```

This is an **illustrative snippet** importing `java.util.*` and `java.util.stream.*`.

`spliteratorUnknownSize` is useful when **the element count of the iterator is unknown**. Do not guess `SIZED`; this adapter handles sizing appropriately for unknown-size sources. `NONNULL` is safe here because `List.of` forbids nulls. If the iterator can yield null, omit `NONNULL`.

### Should You Run Parallel Over an Iterator?

An iterator adapter **does not turn an iterator into an efficiently splittable source**. Some adapters batch elements to split, with effectiveness depending on the source. In particular, iterators backed by I/O, data cursors, or stateful clients generally lack safe concurrent access.

Therefore, default to `false` (sequential) unless you have specific justification and tests for enabling parallel. If effective parallelism is desired, design the source for clean partitioning (such as index ranges, independent file regions, or materialized chunks).

### An Iterator Is a Single-Pass Source

An iterator carries consumable state; a Stream built from it is also **single-use**. Never create two streams over the same iterator expecting both to read all records again. When multiple passes are required, create an iterable capable of spawning fresh iterators or snapshot the data if the source permits.

## 7. Custom Spliterator.OfInt: A Splittable Generator

This is the central example: generating integers in the half-open interval `[startInclusive,endExclusive)` without storing them in a List or array. `IntStream.range` already solves this in the JDK; we write it ourselves to **understand the Spliterator contract**, not as advice to replace `IntStream.range` in everyday code.

```java
static final class RangeSpliterator implements Spliterator.OfInt {
    private int cursor;
    private final int fence;

    RangeSpliterator(int startInclusive, int endExclusive) {
        if (startInclusive > endExclusive) {
            throw new IllegalArgumentException("start > end");
        }
        this.cursor = startInclusive;
        this.fence = endExclusive;
    }

    @Override
    public boolean tryAdvance(IntConsumer action) {
        Objects.requireNonNull(action);
        if (cursor >= fence) {
            return false;
        }
        action.accept(cursor++);
        return true;
    }

    @Override
    public Spliterator.OfInt trySplit() {
        int lo = cursor;
        int mid = lo + (fence - lo) / 2;
        if (lo >= mid) {
            return null;
        }
        cursor = mid;
        return new RangeSpliterator(lo, mid);
    }

    @Override
    public long estimateSize() {
        return (long) fence - cursor;
    }

    @Override
    public int characteristics() {
        return ORDERED | SIZED | SUBSIZED | IMMUTABLE | NONNULL;
    }
}
```

This is an **illustrative class snippet**, requiring imports `java.util.Objects`, `java.util.Spliterator`, `java.util.function.IntConsumer`, and placement in an appropriate class/file. A complete standalone version appears later.

### Method-by-Method Analysis

- **Constructor**: sets `cursor` and `fence`; rejects inverted bounds.
- **`tryAdvance`**: if elements remain, invokes consumer with the current value and increments cursor; when exhausted, returns false.
- **`trySplit`**: returns the **first half** of the remaining range and keeps the second half in the current instance.
- **`estimateSize`**: returns remaining un-emitted elements, exact when no interference occurs.
- **`ORDERED`**: numbers are emitted in ascending index order from the source.
- **`SIZED` + `SUBSIZED`**: both root and all split branches know exact length.
- **`IMMUTABLE`**: generator relies only on fixed bounds and internal cursor, independent of any externally mutated collection.
- **`NONNULL`**: primitive `int` has no null value.

**Technical limitation of this snippet:** `fence - lo` computed in `int` can overflow when the range spans from large negative values to large positive values. In the complete program below, we use `long` arithmetic to handle that case. Always account for boundary conditions when writing general spliterators; small illustrative snippets are not drop-in implementations for arbitrary `int` intervals.

### Creating a Stream from a Custom Spliterator

```java
IntStream numbers = StreamSupport.intStream(
        new RangeSpliterator(1, 6), false);

System.out.println(numbers.sum()); // 15
```

This illustrative snippet assumes `RangeSpliterator` is defined and `IntStream`, `StreamSupport` are imported. Each value `1,2,3,4,5` is emitted once without omission or duplication. To run in parallel, set the flag to `true`:

```java
int[] squares = StreamSupport.intStream(
        new RangeSpliterator(1, 6), true)
        .map(n -> n * n)
        .toArray();

System.out.println(Arrays.toString(squares)); // [1, 4, 9, 16, 25]
```

This is an illustration; `toArray()` preserves encounter order for ordered sources even though branches may execute concurrently. Never infer from the resulting array's order that mapper invocations ran sequentially.

## 8. Arithmetic Overflow When Splitting Large int Ranges

To avoid overflow when halving an interval, do the arithmetic in `long`:

```java
long remaining = (long) fence - cursor;
long middle = (long) cursor + remaining / 2;
int mid = (int) middle;
```

This is an illustrative snippet inside `trySplit`. Both endpoints are `int`, so the midpoint always fits within `int`, making the cast back after `long` math valid. This approach is safe across `Integer.MIN_VALUE` to `Integer.MAX_VALUE`, spanning **4,294,967,295** values — exceeding `Integer.MAX_VALUE` yet representable in `long`.

Likewise, `estimateSize()` should return `(long) fence - cursor`, not `fence - cursor` in `int` converted to `long` afterward. Convert to `long` **before subtracting** to prevent overflow.

Spliterator indices/ranges are one aspect of the data, not a mandate to force every numeric domain into `int`. If a problem exceeds `long`, define a `BigInteger` or alternative range model and assess whether Stream is still the right tool.

## 9. Supplier Overload: Deferring Source Acquisition

The overload taking `Supplier<? extends Spliterator<T>>` creates a stream **without acquiring the spliterator immediately when `StreamSupport.stream` is called**.

```java
AtomicInteger calls = new AtomicInteger();

Supplier<Spliterator<String>> source = () -> {
    calls.incrementAndGet();
    return List.of("alpha", "beta").spliterator();
};

Stream<String> lazy = StreamSupport.stream(
        source,
        Spliterator.ORDERED | Spliterator.SIZED
                | Spliterator.SUBSIZED,
        false);

System.out.println(calls.get()); // 0
System.out.println(lazy.map(String::toUpperCase).toList());
// [ALPHA, BETA]
System.out.println(calls.get()); // 1
```

This illustration requires imports `AtomicInteger`, `Supplier`, `Spliterator`, `StreamSupport`, `Stream`, `List`. The Supplier is called **once after the terminal operation starts**. Never assume `stream(...)` has already queried the source just because a Stream object exists.

### Do Not Use Supplier to Mask Dangerous State Changes

Supplier reads data when the terminal starts, yet another thread could still modify the data during traversal. Deferral does not solve **interference**. Pick one of these strategies:

- **Immutable/snapshot** source.
- Source with appropriate concurrency semantics.
- Exclusive ownership during traversal.
- Synchronize or partition data before starting, if genuinely necessary.

If `size` changes while reading, reporting `SIZED` merely because the size was accurate when the Stream was constructed is wrong.

### Supplier Characteristics Must Match

The `characteristics` argument in the Supplier overload is an **upfront commitment** about the spliterator to be returned. It must match the characteristics actually reported by that spliterator. The example above uses `List.of(...).spliterator()`, which has at least `ORDERED|SIZED|SUBSIZED`. In real code, verify the exact characteristics of your returned spliterator before declaring the mask; if multiple implementations may be returned conditionally, do not report inconsistent masks.

**Never treat the mask as "flags I'd like Java to try optimizing with."** It is factual source metadata, and mismatches can cause out-of-contract behavior.

## 10. Direct Overload vs. Supplier Overload: When to Use Which?

| Scenario | Approach | Reason |
| --- | --- | --- |
| Already have a reliable immutable/concurrent/late-binding spliterator | `stream(spliterator,parallel)` | Simpler, less indirection |
| Source may mutate before terminal and spliterator creation should be deferred | `stream(supplier,characteristics,parallel)` | Creates source closer to traversal time |
| Source is an unknown-size iterator | `spliteratorUnknownSize` + direct overload | Accurate unknown-size semantics |
| Reading I/O with closeable resources | Dedicated API like `Files.lines` or stream with `onClose` | Explicit lifecycle management |
| Computing over an integer range | `IntStream.range` | JDK already supplies an optimized source |
| Source must split by shard/partition | Custom spliterator or dedicated distribution layer | Each split owns an independent partition |

The Supplier overload is recommended when narrowing the window between source binding and terminal traversal for mutable non-concurrent sources, though **it does not make the source safe under concurrent modification during traversal**.

## 11. Late-Binding and Mutating Sources

A spliterator can be **late-binding**: binding to the source, sizing, or scoping traversal is deferred until traversal, splitting, or relevant queries begin. However, late-binding **depends on the concrete implementation**; not all spliterators are late-binding.

Standard collection spliterators have their own guarantees; to know whether a given type is "fail-fast," "weakly consistent," "immutable," or late-binding, read that class's Javadoc. Never infer that:

- Having a spliterator automatically takes a snapshot.
- Having a Stream means data was copied.
- The Supplier overload is automatically thread-safe.
- Calling `estimateSize()` arbitrarily never triggers binding on any source.

When a source is **mutable** and neither **CONCURRENT** nor **IMMUTABLE**, avoid structural modifications from the start of traversal until the terminal completes. If the application requires concurrent mutations during that window, pick a formal concurrency model or snapshot the data.

## 12. forEachRemaining(): Override or Use the Default?

`Spliterator` provides a default `forEachRemaining` implementation in terms of repeated `tryAdvance` calls. If `tryAdvance` is correct, the default is usually sufficient for small sources and reduces boilerplate.

You may override `forEachRemaining` to optimize bulk traversal, provided you preserve these invariants:

- Never drop or duplicate elements.
- Never emit elements after exhaustion.
- Update cursor/state consistently with other methods.
- Respect encounter order if reporting `ORDERED`.
- Never mutate the source from inside the callback in violation of non-interference.
- Never swallow exceptions or alter `Consumer` semantics.

When correctness is paramount, get `tryAdvance` and `trySplit` solid first, then optimize `forEachRemaining` only if benchmarks justify it.

## 13. Primitive Spliterators and Boxing Cost

`Spliterator.OfInt` feeds `int` elements directly into `IntConsumer`. `StreamSupport.intStream` builds an `IntStream`; `sum`, `average`, `map`, and `filter` avoid boxing `Integer` wrappers.

```java
IntStream numbers = StreamSupport.intStream(
        new RangeSpliterator(1, 5),
        false);

int total = numbers.sum(); // 10
```

This is an illustration requiring the previously defined `RangeSpliterator` class. Likewise, `Spliterator.OfLong` and `OfDouble` pair with `longStream`/`doubleStream`. Never cast `Spliterator<Integer>` arbitrarily to `Spliterator.OfInt`: the two APIs are distinct even though their value types correspond via boxing.

### When to Call boxed()?

When a consumer needs `List<Integer>`:

```java
List<Integer> boxed = StreamSupport.intStream(
        new RangeSpliterator(1, 4), false)
        .boxed()
        .toList();

System.out.println(boxed); // [1, 2, 3]
```

This is an illustration. `boxed()` converts to an object `Stream<Integer>`; use it only when the target API genuinely requires wrappers. If you only need `sum` or `max`, stay in `IntStream` to avoid unnecessary boxing.

## 14. Correct Parallelism Needs Both Work Splitting and Data Independence

`StreamSupport.stream(spliterator,true)` indicates the pipeline may run **in parallel**, yet does not guarantee performance. If `trySplit` always returns null, a source may still execute predominantly sequentially.

For effective parallelism:

1. The source can **split into independent partitions** at reasonable cost.
2. Each partition processes **non-overlapping** elements.
3. Pipeline callbacks are **stateless and non-interfering**.
4. Reductions cleanly combine results from multiple branches.
5. If `ORDERED` is required, the spliterator splits prefix/suffix accurately and the terminal operation preserves order when contracted.
6. Total computation cost outweighs splitting, scheduling, and merging overhead.

### Never Split Using a Shared Unsynchronized Iterator

Design counter-example:

```java
// WRONG PSEUDOCODE:
// Spliterator A and Spliterator B both call iterator.next()
// on an unsynchronized mutable iterator.
```

This is pseudocode, not compilable Java. Branches will race on state, potentially dropping, duplicating, or emitting corrupted elements. Instead, split by index, snapshot chunks, or partition APIs with clear ownership.

### Result Order Differs from Execution Order

An `ORDERED` source can produce ordered results via `toArray`/`toList` even if mappers run out of order across threads. `parallel().forEach(...)` does not promise encounter order; if ordered terminal actions are mandatory, use `forEachOrdered` while understanding ordering overhead.

Avoid using a shared mutable `ArrayList` with `parallel().forEach(list::add)` to collect results manually. Use collectors or `toList`/`toArray`, where the stream library manages semantics properly.

## 15. Streams Do Not Automatically Close Resources After a Terminal Operation

`Stream` provides `close()` and `onClose(Runnable)`. **Ordinary terminal operations do not call `close()` automatically.** For purely in-memory data, this usually does not matter. When a custom spliterator reads a file, socket, or data cursor, lifecycle rules must be explicit.

You can attach a close handler:

```java
Stream<String> stream = StreamSupport.stream(
        spliterator, false)
        .onClose(resource::close);
```

This is an **illustrative snippet**, where `resource` and `spliterator` are application components you define. `onClose` registers an action to run when the stream is closed; it **does not guarantee** the resource closes automatically on `count()`, `findFirst()`, or `toList()`.

Use try-with-resources:

```java
try (Stream<String> stream = StreamSupport.stream(
        spliterator, false).onClose(resource::close)) {
    long count = stream.count();
    System.out.println(count);
}
```

This is an illustration requiring a `resource` with an appropriate `close()`. Exiting the `try` block triggers `Stream.close()`, running close handlers even if the terminal throws an exception, per try-with-resources mechanics. If handlers throw exceptions, Java's suppressed-exception rules apply.

**Ownership note:** avoid closing a resource still used elsewhere in the application if the stream does not own it. When designing an adapter, document who creates it, who closes it, whether it can be re-traversed, and whether parallel execution is allowed.

### onClose Is a Hook, Not a Checkpoint

`onClose` must not be used to run logic needed after **every** terminal operation if the stream is never closed; terminals do not guarantee running the hook. If cleanup must happen reliably, require callers to use try-with-resources or wrap lifecycle management in a stricter API.

## 16. Custom Sources from Cursors: What Makes Them Safe?

Cursors from databases, paginated APIs, or message queues are stateful and involve I/O. A Stream adapter lets callers use pipelines, yet requires additional specification:

- **Single-use:** once read, a cursor does not rewind automatically.
- **Closeable:** ensure closing on early stop (e.g., `findFirst()`) via try-with-resources.
- **Ordering:** report `ORDERED` only if the source defines clear ordering; do not infer it from one observed sequence of records.
- **Sizing:** never report `SIZED` if the source does not know the exact remaining count.
- **Splitting:** `trySplit()==null` is usually safer than fake splitting if the cursor cannot partition independently.
- **Cancellation:** short-circuiting stops calling `tryAdvance` early, which does not mean upstream resources close automatically.
- **I/O errors:** `tryAdvance` declares no checked exceptions; the adapter must choose a sensible unchecked-exception policy or use a different API.
- **Thread safety:** if the cursor does not support concurrent reads, never claim `CONCURRENT` or default to parallel.

Such requirements often make dedicated paging/cursor APIs easier to control than Streams, especially when retries, backpressure, async execution, or deadlines are needed. Do not force every asynchronous data stream into a synchronous Stream.

## 17. Complete Java 17+ Example: Custom Spliterator, Supplier, and Resource Closure

This example demonstrates three sources:

1. **RangeSpliterator** generates integers in a half-open range with balanced splitting and accurate characteristics.
2. **Iterator adapter** creates `Stream<String>` from an unknown-size source.
3. **Supplier overload** proves the source is created lazily when the terminal starts.
4. **onClose** proves the close hook runs only when the stream is closed.

Save as **CustomStreamSupportDemo.java**:

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntConsumer;
import java.util.function.Supplier;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

public class CustomStreamSupportDemo {

    static final class RangeSpliterator implements Spliterator.OfInt {
        private int cursor;
        private final int fence;

        RangeSpliterator(int startInclusive, int endExclusive) {
            if (startInclusive > endExclusive) {
                throw new IllegalArgumentException("start > end");
            }
            cursor = startInclusive;
            fence = endExclusive;
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action);
            if (cursor >= fence) {
                return false;
            }
            action.accept(cursor++);
            return true;
        }

        @Override
        public Spliterator.OfInt trySplit() {
            long remaining = (long) fence - cursor;
            if (remaining < 2) {
                return null;
            }
            int midpoint = (int) ((long) cursor + remaining / 2);
            int start = cursor;
            cursor = midpoint;
            return new RangeSpliterator(start, midpoint);
        }

        @Override
        public long estimateSize() {
            return (long) fence - cursor;
        }

        @Override
        public int characteristics() {
            return ORDERED | SIZED | SUBSIZED | IMMUTABLE | NONNULL;
        }
    }

    public static void main(String[] args) {
        RangeSpliterator range = new RangeSpliterator(1, 7);

        System.out.println("rangeSize=" + range.estimateSize());
        System.out.println("exactSize=" + range.getExactSizeIfKnown());

        int[] squares = StreamSupport.intStream(range, true)
                .map(n -> n * n)
                .toArray();
        System.out.println("squares=" + Arrays.toString(squares));

        int total = StreamSupport.intStream(
                new RangeSpliterator(1, 7), false).sum();
        System.out.println("sum=" + total);

        Iterator<String> iterator =
                List.of("red", "green", "blue").iterator();
        Spliterator<String> fromIterator =
                Spliterators.spliteratorUnknownSize(
                        iterator,
                        Spliterator.ORDERED | Spliterator.NONNULL);

        List<Integer> lengths =
                StreamSupport.stream(fromIterator, false)
                        .map(String::length)
                        .toList();
        System.out.println("iteratorLengths=" + lengths);

        AtomicInteger supplied = new AtomicInteger();
        Supplier<Spliterator<String>> supplier = () -> {
            supplied.incrementAndGet();
            return List.of("alpha", "beta").spliterator();
        };

        Stream<String> late = StreamSupport.stream(
                supplier,
                Spliterator.ORDERED | Spliterator.SIZED
                        | Spliterator.SUBSIZED,
                false);

        System.out.println("supplierBefore=" + supplied.get());
        System.out.println("supplierValues=" +
                late.map(String::toUpperCase).toList());
        System.out.println("supplierAfter=" + supplied.get());

        AtomicBoolean closed = new AtomicBoolean(false);
        try (Stream<String> closeable =
                StreamSupport.stream(
                        List.of("x", "y").spliterator(), false)
                        .onClose(() -> closed.set(true))) {
            System.out.println("closeableCount=" + closeable.count());
            System.out.println("closedInside=" + closed.get());
        }
        System.out.println("closedAfter=" + closed.get());
    }
}
```

Compile/run with **JDK 17 or higher**:

```bash
javac CustomStreamSupportDemo.java
java CustomStreamSupportDemo
```

**Deterministic stdout:**

```text
rangeSize=6
exactSize=6
squares=[1, 4, 9, 16, 25, 36]
sum=21
iteratorLengths=[3, 5, 4]
supplierBefore=0
supplierValues=[ALPHA, BETA]
supplierAfter=1
closeableCount=2
closedInside=false
closedAfter=true
```

### Why Is This Stdout Guaranteed?

1. The range `[1,7)` contains six numbers 1 through 6. `estimateSize()` and `getExactSizeIfKnown()` both return `6` because the implementation accurately reports `SIZED` and has not traversed elements yet.
2. `trySplit()` returns non-overlapping prefixes, so even with `intStream(...,true)` running in parallel, `toArray()` produces the squared array in encounter order: `1,4,9,16,25,36`.
3. A **fresh** `RangeSpliterator` permits calling the `sum()` terminal independently; 1+2+3+4+5+6 equals `21`. Never reuse an instance already consumed by `toArray()`.
4. The iterator adapter reads `red` (3 chars), `green` (5), `blue` (4), preserving encounter order.
5. The Supplier creates the source lazily: before the terminal operation, call count is `0`; when `toList()` requests traversal, the supplier runs once and yields `[ALPHA, BETA]`; afterward call count is `1`.
6. `closeable.count()` returns `2` without **closing itself**, so `closed` remains `false` inside the `try` block.
7. When exiting `try-with-resources`, `Stream.close()` invokes the close handler, making `closedAfter=true`.

The program does not depend on thread counts, parallel callback execution order, or `Spliterator` implementation class names. Every output value is guaranteed by the chosen data and semantics.

## 18. Testing a Custom Spliterator Before Enabling Parallel

A custom spliterator implementation should test both **sequential traversal** and **recursive splitting**. Useful test cases:

| Case | Expected result |
| --- | --- |
| Empty range `[3,3)` | Zero elements, `estimateSize()==0`, `trySplit()==null` |
| Single element `[3,4)` | Emits `3` exactly once |
| Two-element range | Splits into two non-overlapping branches |
| Odd-sized range | Sum of split sizes equals pre-split size |
| Range starting negative | Every element accurate, ascending order |
| Range spanning large negative to positive | No overflow when computing midpoint/remaining |
| After `tryAdvance` | `estimateSize` decreases by exactly one |
| After `trySplit` | Sum of branch sizes equals initial size |
| Traversing all split branches | No missing or duplicated elements |
| Running in parallel | `toArray`/`sum` matches sequential results |
| `characteristics` | Reports only properties that hold |
| Callback throwing exception | Does not mask exception; source state stays well-defined |

### Manual Split Testing

```java
RangeSpliterator parent = new RangeSpliterator(0, 8);
Spliterator.OfInt prefix = parent.trySplit();

System.out.println(prefix.estimateSize()); // 4
System.out.println(parent.estimateSize()); // 4
```

This illustrative snippet uses the class from the program above. For deeper verification, drain both branches into arrays and compare against `[0,1,2,3,4,5,6,7]`. Check **size and order** separately: matching total size alone does not prove no elements were dropped or duplicated.

### Testing Sources Without Fixed Size

If a source reads from a remote cursor with unknown exact count, do not expect `getExactSizeIfKnown()` to return a positive number. For non-`SIZED` spliterators, this API returns `-1` per contract. Test with mock sources of varying element counts to verify downstream code does not rely on false sizing.

## 19. Common Contract Violations

### Mistake 1 — tryAdvance Returns true Without Emitting an Element

```java
// WRONG PSEUDOCODE:
// boolean tryAdvance(Consumer<T> action) {
//     if (empty) return true; // must be false
// }
```

This is pseudocode. The stream may loop infinitely or return wrong results because the implementation claims elements remain without passing one to the consumer.

### Mistake 2 — trySplit Returns a Branch Sharing Data with Parent

If both the returned branch and parent read `[0,8)`, every element can be duplicated during parallel traversal. Properly **partition ownership** and update the parent immediately on split.

### Mistake 3 — ORDERED but trySplit Returns Suffix

For ordered sources, `trySplit` returns the **prefix** per contract. If an implementation returns the suffix and keeps the prefix in parent, encounter-order-preserving terminals produce wrong results. Verify splitting with `toArray`, not just `sum` (summing can hide ordering bugs).

### Mistake 4 — SIZED Based on a Guess

A source filtering records by condition cannot report exact size based only on raw pre-filter record counts. False `SIZED` can cause the Stream API to pre-allocate wrong memory or make invalid optimizations.

### Mistake 5 — Reporting SORTED When Not Actually Sorted

`SORTED` commits to comparator/natural order. If falsely reported, `sorted()` or related operations may trust the flag and skip necessary sorting. When `SORTED` is set, `getComparator()` must follow the contract.

### Mistake 6 — Reporting IMMUTABLE on an Ordinary Mutable Source

A fixed-length array does not imply immutable element values. If another thread mutates elements during traversal, a custom spliterator must not report `IMMUTABLE` and treat mutations as safe.

### Mistake 7 — Wrong Mask in the Supplier Overload

`StreamSupport.stream(supplier,flags,parallel)` relies on `flags` declared before the supplier creates the source. If those flags disagree with the real spliterator, behavior is no longer guaranteed. When unsure, use a spliterator with an explicit contract, or clarify the source before building the stream.

### Mistake 8 — Forgetting to Close I/O Sources

`findFirst()` can stop early, yet does not close a socket/file/cursor. Terminal operations do not automatically close streams. Attach `onClose` and require try-with-resources, or use a dedicated API managing lifetime.

### Mistake 9 — Using a Stream Twice

Once a terminal operation runs, `Stream<T>` is consumed. To traverse a source again, create a **fresh** stream from a repeatable source; single-pass iterators/cursors usually cannot rewind.

### Mistake 10 — Turning on Parallel Just by Passing boolean true

`true` does not make a source efficiently splittable, thread-safe, or faster. Check `trySplit`, workload, callback side effects, and contention.

### Mistake 11 — Using StreamSupport Where a Standard API Fits Better

`IntStream.range`, `List.stream`, and `Files.lines` usually mean less code and lower risk than custom sources. Invest in a custom spliterator only when you genuinely need a new source model or specific characteristics/splitting.

## 20. Workflow for Designing a Custom Stream Source

1. **Characterize the data:** finite/infinite, immutable/mutable, exact size known, ordered?
2. **Define ownership:** single-pass or repeatable source? Who closes it?
3. **Pick stream type:** reference, `IntStream`, `LongStream`, or `DoubleStream`?
4. **Check built-in adapters first:** `Collection.stream`, `Arrays.stream`, `IntStream.range`, `Spliterators.spliteratorUnknownSize`.
5. **Define traversal:** what does `tryAdvance` do when items remain vs. exhausted? How are errors surfaced?
6. **Define splitting:** can it partition without overlap? If not, have `trySplit` return null.
7. **Set minimal accurate characteristics:** never report `SIZED`, `SORTED`, `CONCURRENT`, or `IMMUTABLE` unless proven.
8. **Decide late binding:** create spliterator upfront or via supplier when terminal starts?
9. **Design resource lifecycle:** use `onClose` and try-with-resources? Handle short-circuiting?
10. **Test correctness:** empty source, tiny source, large bounds, single/repeated splits, exceptions, mutable sources.
11. **Evaluate parallel:** only when splitting and downstream operations fit; benchmark if performance matters.
12. **Document the API:** can callers invoke again, run in parallel, mutate source, or are they required to close?

### When Should Data Not Be Turned into a Stream?

A remote API requiring **backpressure, retries, cross-system cancellation, timeouts, or async notifications** often fits a specialized abstraction better. Java `Stream` is a synchronous pull pipeline; a custom adapter does not magically make it a reactive stream. Forcing the wrong model can yield concise code with poor error/resource handling.

## 21. Practice Exercises with Guided Answers

**Exercise 1 — Iterator adapter.** Given an `Iterator<String>` of unknown size, use `Spliterators.spliteratorUnknownSize(iterator,Spliterator.ORDERED)` and `StreamSupport.stream(...,false)` to count non-empty strings. **Answer:** create stream from adapter, `filter(s -> !s.isEmpty()).count()`; do not declare `SIZED`.

**Exercise 2 — Primitive stream.** From a `Spliterator.OfInt`, which API creates an `IntStream`? **Answer:** `StreamSupport.intStream(spliterator,false)` or the supplier overload; do not wrap into `Stream<Integer>`.

**Exercise 3 — SIZED.** Can a source that always emits 5 elements and decrements `estimateSize` by 1 on each `tryAdvance` report `SIZED`? **Answer:** yes, provided this commitment holds across all traversals without mutation or interference.

**Exercise 4 — SUBSIZED.** If a split branch does not know its exact size, can the parent report `SUBSIZED`? **Answer:** no; this flag applies to every spliterator produced by splitting.

**Exercise 5 — ORDERED.** Can source `[9,1,7]` report `ORDERED`? **Answer:** yes if `9,1,7` is a defined encounter order; do not report `SORTED` because of that.

**Exercise 6 — Split.** Splitting `[0,9)` into `[0,4)` and `[4,9)`: do they overlap? How many total elements? **Answer:** no overlap; 4+5=9.

**Exercise 7 — Supplier.** A `Supplier<Spliterator<String>>` is passed to `StreamSupport.stream`. When is the supplier called per contract? **Answer:** after the terminal operation begins, at most once; not when constructing the Stream.

**Exercise 8 — Resource.** Why might `stream.findFirst()` not release a cursor? **Answer:** terminal operations do not close Streams automatically. Use try-with-resources and a close handler/adapter establishing ownership.

**Exercise 9 — Parallel.** A custom spliterator has `trySplit()==null`. Does `parallel=true` automatically make it run efficiently across multiple cores? **Answer:** no; the source cannot split work well, severely limiting parallelization.

**Exercise 10 — Distinct flag.** If a source has duplicates yet declares `DISTINCT`, what can happen? **Answer:** optimizations can rely on the false promise, making results unreliable under contract.

**Exercise 11 — Range overflow.** Why use `(long) fence - cursor` instead of `(long)(fence - cursor)`? **Answer:** the second can overflow during `int` subtraction before widening.

**Exercise 12 — Output order.** A custom spliterator reports `ORDERED` and splits properly into prefix/suffix. Does `parallel().map(...).toArray()` return elements in callback completion order? **Answer:** no; the output array preserves encounter order even if execution order differs.

## 22. Quick Summary

- **`StreamSupport` creates Streams from `Spliterator`s**; it does not automatically make sources thread-safe, immutable, or self-closing.
- **`Spliterator` is a contract for traversal + splitting + characteristics**, not merely an iterator with a new name.
- **`tryAdvance`** emits exactly one element when returning true; **`trySplit`** splits without losing/duplicating elements and returns a prefix for ordered sources.
- Declare **ORDERED, SIZED, SUBSIZED, DISTINCT, SORTED, IMMUTABLE, CONCURRENT** only when invariants prove them true.
- **`stream(supplier,characteristics,parallel)`** defers spliterator creation until terminal execution; the mask must match the actual spliterator.
- **`Spliterators.spliteratorUnknownSize`** is a good adapter for unknown-size Iterators.
- **`intStream`/`longStream`/`doubleStream`** accept primitive spliterators, usually avoiding boxing in numeric calculations.
- Parallel execution requires **proper splitting** and safe callbacks, not just setting `true`.
- **`onClose` + try-with-resources** is the right pattern when a source holds files/cursors/sockets; terminal operations do not close resources automatically.
- Before writing a custom source, verify whether **`Collection.stream`, `Arrays.stream`, `IntStream.range`, or `Files.lines`** already solves the problem.

### Official Documentation

- [Java SE 25 — StreamSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html)
- [Java SE 25 — Spliterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html)
- [Java SE 25 — Spliterators](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterators.html)
- [Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 25 — IntStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html)
- [Java SE 25 — java.util.stream package: non-interference, side effects, parallel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)

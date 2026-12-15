# Building Custom Stream Sources with Spliterator in Java 8

## 1. When Do You Need a Custom `Spliterator`?

The Stream API usually pulls elements from a `Collection`, an array, or built-in factories:

~~~java
List<Order> orders = loadOrders();

long total = orders.stream()
    .filter(Order::isPaid)
    .count();
~~~

Not every data source is a `Collection`. Data may come from an index range in an array or buffer, a cursor reading data in chunks, a tree or graph structure, a value generator, an `Iterator` provided by a third-party library, or an internal source that must be partitioned into independent slices.

In those cases, you can build a `Stream` from a custom source using `Spliterator` and `StreamSupport`.

A `Spliterator` describes how to **traverse** and **partition** a data source. It lets a Stream fetch one element at a time, process all remaining elements, or split the source into smaller parts for parallel processing. That is the main difference from `Iterator`: `Spliterator` defines the `trySplit()` protocol for partitioning data.

The Knowledge article **"Building Custom Stream Sources with Spliterator"** belongs to the **Practice** group, **Java 8** module. It walks from the `Spliterator` contract to creating Streams with `StreamSupport`, building an exact-sized `Spliterator`, balanced splitting, declaring characteristics, primitive specializations, wrapping an `Iterator` as a Stream source, handling mutable sources via late binding, and testing correctness across both sequential and parallel streams.

**Goal:** build a custom Stream source when the JDK has no built-in adapter, describe data characteristics accurately, and partition the source safely so Streams can run in parallel when beneficial.

## 2. How `Spliterator` and `StreamSupport` Work Together

A Stream pipeline has three parts:

1. **Source:** provides elements.
2. **Intermediate operations:** transformations such as `filter`, `map`, `distinct`, or `sorted`.
3. **Terminal operation:** triggers traversal and produces a result such as `collect`, `count`, `sum`, or `forEach`.

`Spliterator` is the interface a `Stream` uses to pull elements from the source. `StreamSupport` is a low-level utility for creating a `Stream` from a `Spliterator` or from a `Supplier` of a `Spliterator`.

Basic flow:

~~~text
Custom data source
        |
        v
   Spliterator
   |          |
   |          +---- trySplit() -> child Spliterator
   |
   +---- tryAdvance() / forEachRemaining()
        |
        v
 StreamSupport.stream(...)
        |
        v
 filter / map / reduce / collect
        |
        v
 terminal operation
        |
        v
   result
~~~

Creating a general Stream:

~~~java
Spliterator<Order> spliterator = createOrderSpliterator();

Stream<Order> stream =
    StreamSupport.stream(spliterator, false);
~~~

The second `boolean` parameter chooses whether the `Stream` is sequential or parallel:

~~~java
Stream<Order> sequential =
    StreamSupport.stream(createOrderSpliterator(), false);

Stream<Order> parallel =
    StreamSupport.stream(createOrderSpliterator(), true);
~~~

For primitive data, use the specialized factories:

~~~java
IntStream values =
    StreamSupport.intStream(createIntSpliterator(), false);

LongStream ids =
    StreamSupport.longStream(createLongSpliterator(), true);

DoubleStream measurements =
    StreamSupport.doubleStream(createDoubleSpliterator(), false);
~~~

`Spliterator` describes traversal and partitioning; it is not an `Executor` and does not control application thread policies. `StreamSupport` factories in Java 8 accept a sequential/parallel flag, not an `Executor`. Partition control comes from designing `trySplit()`; execution-resource control is a separate concern of the system running the Stream.

## 3. Four Core Methods

A custom `Spliterator` usually centers on four methods:

| Method | Responsibility |
| --- | --- |
| `tryAdvance(action)` | Fetch and pass exactly one element to `action`; return `true` if an element existed |
| `forEachRemaining(action)` | Process all remaining elements sequentially |
| `trySplit()` | Split remaining data and return a child `Spliterator`, or `null` if unsplittable |
| `estimateSize()` | Estimate the number of remaining elements |

Additionally, `characteristics()` describes source properties the Stream can use to optimize execution.

### `tryAdvance()`

`tryAdvance()` performs one traversal step:

~~~java
public boolean tryAdvance(Consumer<? super T> action) {
    Objects.requireNonNull(action, "action");

    if (!hasNextElement()) {
        return false;
    }

    T value = nextElement();
    action.accept(value);
    return true;
}
~~~

Key contract rules:

- Return `true` if an element existed at the start of the call and `action` was invoked with that element.
- Return `false` when no elements remain.
- An element already returned must never be returned again in the same traversal.
- If `action` throws an exception, propagate it to the caller.

For a `Spliterator` with an encounter order, elements must be yielded in that order.

### `forEachRemaining()`

`forEachRemaining()` processes all remaining elements on the current thread:

~~~java
public void forEachRemaining(Consumer<? super T> action) {
    Objects.requireNonNull(action, "action");

    while (tryAdvance(action)) {
        // tryAdvance already passed the element to action.
    }
}
~~~

The interface provides a default implementation based on `tryAdvance()`. Override it if the source supports faster bulk traversal, such as walking an array slice or reading sequentially from a buffer.

Never call `forEachRemaining()` and expect the `Spliterator` to still hold unconsumed elements: it consumes everything remaining.

### `trySplit()`

`trySplit()` is the most important method if parallel streams are to be supported.

When splittable, it returns a child `Spliterator` covering a slice of elements while the original `Spliterator` retains the remainder. The two partitions must neither overlap nor omit any element.

If `ORDERED`, the returned `Spliterator` must contain a **strict prefix** of the encounter order. For example, `[1, 2, 3, 4, 5, 6, 7, 8]` may split into:

~~~text
Child Spliterator:    [1, 2, 3, 4]
Original Spliterator: [5, 6, 7, 8]
~~~

Balanced splitting generally improves parallel efficiency. A split does not have to be an exact half, though extreme skew or costly splitting logic can erase parallel speedups.

When no further splitting is possible, return `null`. For finite sources, repeated splitting must eventually terminate.

### `estimateSize()`

`estimateSize()` returns the remaining element count or a useful estimate. If the exact size is known, declare `SIZED` and return the exact remaining count.

If the size is unknown, return `Long.MAX_VALUE`. When a `Spliterator` declares `SIZED`, `estimateSize()` must reflect the exact remaining count per contract.

After a split, the sum of both halves' sizes must match the size before splitting. If `SUBSIZED` is declared, both halves and every recursively split child must also know their exact sizes.

## 4. Characteristics: Declare Only What You Guarantee

`characteristics()` returns a bitmask describing the source. Common flags:

| Flag | Meaning | Declare Only When |
| --- | --- | --- |
| `ORDERED` | Defined encounter order exists | Element order is meaningful and guaranteed |
| `DISTINCT` | No duplicate elements | Every element occurs at most once |
| `SORTED` | Elements follow a defined sort order | Source is genuinely sorted; `getComparator()` matches |
| `SIZED` | Exact remaining element count is known | `estimateSize()` is always exact |
| `NONNULL` | No `null` elements | Source guarantees every element is non-null |
| `IMMUTABLE` | Source structure cannot change | Elements cannot be added/removed during traversal |
| `CONCURRENT` | Source supports concurrent updates per contract | Source has explicit concurrency semantics |
| `SUBSIZED` | All child `Spliterator`s are `SIZED` and `SUBSIZED` | `trySplit()` always preserves exact sizes |

Combine flags using bitwise OR:

~~~java
return ORDERED | DISTINCT | SIZED | NONNULL | IMMUTABLE | SUBSIZED;
~~~

**Declaring false characteristics is more dangerous than omitting them.** Streams may optimize pipelines based on flags. Claiming `SIZED` with inaccurate estimates, `DISTINCT` when duplicates exist, or `IMMUTABLE` while the source mutates can produce wrong results or undefined behavior.

### `ORDERED` and `SORTED` are not the same

`ORDERED` means encounter order is defined. A list with insertion order is `ORDERED` even if unsorted by value.

`SORTED` means elements adhere to a defined sort order. For natural ordering, `getComparator()` must return `null`. For a custom comparator, return that `Comparator`. If `SORTED` is not declared, the default `getComparator()` implementation throws `IllegalStateException`.

### `SIZED` and `SUBSIZED`

- `SIZED`: exact size of the remaining elements is known.
- `SUBSIZED`: every `Spliterator` produced by `trySplit()`, across all recursive splits, is also `SIZED` and `SUBSIZED`.

A source whose initial total size is known, yet whose splits have sizes that cannot be computed exactly, may declare `SIZED` without `SUBSIZED`.

### `IMMUTABLE` and `CONCURRENT`

`IMMUTABLE` means the source structure cannot be modified during traversal. `CONCURRENT` means the source safely supports concurrent modifications according to its own contract.

Never mark a custom `ArrayList` wrapper as `CONCURRENT` merely because multiple threads read it. Concurrent reads and concurrent structural mutation are completely different. For mutable non-concurrent sources, establish clear binding and structural interference detection rules.

## 5. Designing a `Spliterator` That Splits Efficiently

For indexable data sources, a simple design keeps two bounds:

- `current`: position of the next element;
- `fence`: exclusive upper bound.

Example range `[start, end)`:

~~~text
current                         fence
   |                               |
   v                               v
   [  remaining elements, last    )
~~~

`tryAdvance()` takes `current` and increments `current`. `trySplit()` computes the midpoint, creates a child `Spliterator` for `[current, midpoint)`, and advances the original `Spliterator`'s `current` to `midpoint`.

~~~text
Before split:
[ current ------------------------- fence )

After split:
[ current -------- middle ) [ middle -------- fence )
  Child Spliterator               Original Spliterator
~~~

This design fits arrays, index slices, numeric ranges, and key/range-partitioned sources.

### Principles to maintain

1. Never emit the same element to both branches.
2. Never skip an element at the split boundary.
3. If `ORDERED`, return the strict prefix as the child.
4. `trySplit()` should be cheap and avoid scanning the whole source to split.
5. `estimateSize()` decreases accurately on every split.
6. Repeated splitting stops once the remaining slice is too small.
7. Each `Spliterator` instance is used by at most one thread at a time.
8. Never share a mutable cursor across child `Spliterator`s without explicit partitioning.

## 6. Example 1 — Building a Complete `IntRangeSpliterator`

File **`IntRangeSpliteratorDemo.java`** supplies integers over `[startInclusive, endExclusive)`. It implements `Spliterator.OfInt` and `IntStream` to avoid `Integer` boxing when traversing primitive values.

A subtle detail: `current` and `fence` are `long`. That allows covering the entire `int` domain from `Integer.MIN_VALUE` to `Integer.MAX_VALUE` using an exclusive fence of `Integer.MAX_VALUE + 1` without integer overflow.

~~~java
import java.util.*;
import java.util.stream.*;
import java.util.function.IntConsumer;

public class IntRangeSpliteratorDemo {
    static final class IntRangeSpliterator implements Spliterator.OfInt {
        private long current;
        private final long fence;

        IntRangeSpliterator(long startInclusive, long endExclusive) {
            if (startInclusive > endExclusive) {
                throw new IllegalArgumentException("start > end");
            }
            if (startInclusive < Integer.MIN_VALUE
                    || endExclusive > (long) Integer.MAX_VALUE + 1L) {
                throw new IllegalArgumentException("range outside int domain");
            }
            this.current = startInclusive;
            this.fence = endExclusive;
        }

        public OfInt trySplit() {
            long remaining = fence - current;
            if (remaining <= 1L) return null;
            long middle = current + remaining / 2L;
            IntRangeSpliterator prefix =
                new IntRangeSpliterator(current, middle);
            current = middle;
            return prefix;
        }

        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action, "action");
            if (current >= fence) return false;
            action.accept((int) current++);
            return true;
        }

        public void forEachRemaining(IntConsumer action) {
            Objects.requireNonNull(action, "action");
            while (current < fence) {
                action.accept((int) current++);
            }
        }

        public long estimateSize() {
            return fence - current;
        }

        public int characteristics() {
            return ORDERED | DISTINCT | SORTED | SIZED
                | NONNULL | IMMUTABLE | SUBSIZED;
        }

        public Comparator<? super Integer> getComparator() {
            return null;
        }
    }

    public static void main(String[] args) {
        IntRangeSpliterator root = new IntRangeSpliterator(1, 11);
        long initial = root.estimateSize();
        Spliterator.OfInt prefix = root.trySplit();
        long prefixSize = prefix.estimateSize();
        long remainderSize = root.estimateSize();

        List<Integer> splitValues = new ArrayList<Integer>();
        prefix.forEachRemaining((int value) -> splitValues.add(value));
        root.forEachRemaining((int value) -> splitValues.add(value));

        int sequentialSum = StreamSupport
            .intStream(new IntRangeSpliterator(1, 11), false)
            .sum();
        int parallelSum = StreamSupport
            .intStream(new IntRangeSpliterator(1, 11), true)
            .sum();
        List<Integer> parallelOrder = StreamSupport
            .intStream(new IntRangeSpliterator(1, 6), true)
            .boxed()
            .collect(Collectors.toList());

        if (initial != 10L) throw new AssertionError("initial size");
        if (prefixSize != 5L) throw new AssertionError("prefix size");
        if (remainderSize != 5L) throw new AssertionError("remaining size");
        if (!splitValues.equals(Arrays.asList(
                1, 2, 3, 4, 5, 6, 7, 8, 9, 10))) {
            throw new AssertionError("split coverage/order: " + splitValues);
        }
        if (sequentialSum != 55 || parallelSum != 55) {
            throw new AssertionError("stream sum");
        }
        if (!parallelOrder.equals(Arrays.asList(1, 2, 3, 4, 5))) {
            throw new AssertionError("parallel encounter order");
        }

        IntRangeSpliterator fullIntDomain =
            new IntRangeSpliterator(
                Integer.MIN_VALUE, (long) Integer.MAX_VALUE + 1L);
        long fullSize = fullIntDomain.estimateSize();
        Spliterator.OfInt fullPrefix = fullIntDomain.trySplit();
        long splitTotal =
            fullPrefix.estimateSize() + fullIntDomain.estimateSize();
        if (fullSize != 4294967296L || splitTotal != fullSize) {
            throw new AssertionError("long range accounting");
        }

        System.out.println("initialEstimate=" + initial);
        System.out.println("prefixEstimate=" + prefixSize);
        System.out.println("remainingEstimate=" + remainderSize);
        System.out.println("splitEncounterOrder=" + splitValues);
        System.out.println("sequentialSum=" + sequentialSum);
        System.out.println("parallelSum=" + parallelSum);
        System.out.println("parallelEncounterOrder=" + parallelOrder);
        System.out.println("fullIntDomainSize=" + fullSize);
        System.out.println("splitSizesPreserveTotal="
            + (splitTotal == fullSize));
        System.out.println("sortedComparatorIsNatural="
            + (new IntRangeSpliterator(1, 2).getComparator() == null));
        System.out.println("PASS");
    }
}
~~~

Compile and run with JDK 8:

~~~bash
javac -encoding UTF-8 IntRangeSpliteratorDemo.java
java IntRangeSpliteratorDemo
~~~

Or use a modern JDK to verify Java 8 source/API compatibility:

~~~bash
javac --release 8 -encoding UTF-8 IntRangeSpliteratorDemo.java
java IntRangeSpliteratorDemo
~~~

**Verified compiled and executed stdout:**

~~~text
initialEstimate=10
prefixEstimate=5
remainingEstimate=5
splitEncounterOrder=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
sequentialSum=55
parallelSum=55
parallelEncounterOrder=[1, 2, 3, 4, 5]
fullIntDomainSize=4294967296
splitSizesPreserveTotal=true
sortedComparatorIsNatural=true
PASS
~~~

### Why is this implementation correct?

- The range uses an exclusive fence, giving every element a unique slot.
- `tryAdvance()` advances `current` exactly once after reading an element.
- `trySplit()` returns the prefix from `current` to `middle`, then moves `current` to `middle`.
- `estimateSize()` equals `fence - current`, always exact.
- Each sub-spliterator preserves the exact same split rules and exact sizing.
- The sequence is strictly increasing, distinct, non-null, and independent of any mutable collection.
- `SORTED` uses natural ordering, so `getComparator()` returns `null`.
- Primitive `IntConsumer` avoids boxing during integer traversal.

The example also tests the full `int` range. Total element count is 4,294,967,296, exceeding `int` range; hence cursors and size arithmetic must use `long`.

## 7. Creating General Streams from an Existing `Iterator`

When a source already exposes an `Iterator` and no custom splitting algorithm is needed, you do not have to write a `Spliterator` class from scratch. The JDK provides adapters in `Spliterators`.

### Unknown size

Use `spliteratorUnknownSize()`:

~~~java
Iterator<String> iterator =
    Arrays.asList("alpha", "beta", "gamma").iterator();

Spliterator<String> spliterator =
    Spliterators.spliteratorUnknownSize(
        iterator,
        Spliterator.ORDERED | Spliterator.NONNULL
    );

Stream<String> stream =
    StreamSupport.stream(spliterator, false);
~~~

This adapter does not declare `SIZED` because the initial count is unknown. `estimateSize()` returns `Long.MAX_VALUE` when size is unknown. It supports limited batch splitting, though usually without balanced partitioning like index- or size-aware sources.

### Exact known size

When the exact number of remaining elements is known, use:

~~~java
Spliterator<String> spliterator =
    Spliterators.spliterator(
        iterator,
        exactRemainingCount,
        Spliterator.ORDERED | Spliterator.NONNULL
    );
~~~

`exactRemainingCount` must equal the exact number of elements the iterator will actually yield. Declaring a wrong size invalidates traversal and splitting behavior.

### Example 2 — Adapter for an unknown-size iterator

File **`UnknownSizeIteratorDemo.java`** turns an iterator into a sequential Stream while verifying `estimateSize()` and output.

~~~java
import java.util.*;
import java.util.stream.*;

public class UnknownSizeIteratorDemo {
    public static void main(String[] args) {
        Iterator<String> iterator =
            Arrays.asList("alpha", "beta", "gamma").iterator();
        Spliterator<String> spliterator =
            Spliterators.spliteratorUnknownSize(
                iterator,
                Spliterator.ORDERED | Spliterator.NONNULL);
        long estimateBefore = spliterator.estimateSize();

        List<String> result = StreamSupport
            .stream(spliterator, false)
            .map(value -> value.toUpperCase(Locale.ROOT))
            .collect(Collectors.toList());

        if (estimateBefore != Long.MAX_VALUE) {
            throw new AssertionError("unknown size estimate");
        }
        if (!result.equals(Arrays.asList("ALPHA", "BETA", "GAMMA"))) {
            throw new AssertionError("result: " + result);
        }
        System.out.println("estimateBefore=" + estimateBefore);
        System.out.println("result=" + result);
        System.out.println("PASS");
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 UnknownSizeIteratorDemo.java
java UnknownSizeIteratorDemo
~~~

**Verified stdout:**

~~~text
estimateBefore=9223372036854775807
result=[ALPHA, BETA, GAMMA]
PASS
~~~

If the source is actually a `Collection`, prefer the `Collection`'s own `spliterator()` or `Spliterators.spliterator(collection, characteristics)`. The JDK already knows standard collections' internal structures and traversal policies; wrapping their `Iterator` loses sizing and efficient splitting metadata the source already had.

## 8. Mutable Sources and Late Binding

With mutable sources like `ArrayList`, a subtle issue arises: acquiring a `Spliterator` too early risks the source changing before the `Stream` begins traversing.

One way to narrow the interference window is using the `StreamSupport` overload taking a `Supplier`:

~~~java
Stream<T> stream = StreamSupport.stream(
    () -> source.spliterator(),
    characteristics,
    false
);
~~~

The `Supplier` acquires the `Spliterator` only when the terminal operation starts traversal. Modifications made **before traversal begins** are therefore reflected in the stream.

The characteristics passed to `StreamSupport` must match the characteristics of the `Spliterator` returned by the `Supplier`. Never declare extra flags the source does not guarantee.

Late binding does not grant permission to mutate the source while the `Stream` is running. Once a terminal operation starts, never structurally modify a non-concurrent source. Depending on the implementation, that can trigger `ConcurrentModificationException` or undefined behavior.

### Example 3 — `Supplier` creating the `Spliterator` when traversal begins

File **`LateBindingStreamDemo.java`** builds the `Stream` first, appends an element to `ArrayList`, and only then invokes the terminal operation. The `Supplier` retrieves the `Spliterator` after the source was updated.

~~~java
import java.util.*;
import java.util.stream.*;

public class LateBindingStreamDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<String>();
        source.add("alpha");
        int characteristics = Spliterator.ORDERED
            | Spliterator.SIZED
            | Spliterator.SUBSIZED;

        Stream<String> stream = StreamSupport.stream(
            () -> source.spliterator(),
            characteristics,
            false);

        source.add("beta");
        List<String> result = stream.collect(Collectors.toList());

        if (!result.equals(Arrays.asList("alpha", "beta"))) {
            throw new AssertionError("late-bound result: " + result);
        }
        System.out.println("result=" + result);
        System.out.println("lateBindingObserved=true");
        System.out.println("PASS");
    }
}
~~~

~~~bash
javac --release 8 -encoding UTF-8 LateBindingStreamDemo.java
java LateBindingStreamDemo
~~~

**Verified stdout:**

~~~text
result=[alpha, beta]
lateBindingObserved=true
PASS
~~~

`ArrayList.spliterator()` provides `ORDERED`, `SIZED`, and `SUBSIZED`; it is late-binding and fail-fast. This example modifies the list only before the terminal operation begins. Never add/remove elements while `collect` is running.

## 9. When to Use `Spliterators.AbstractSpliterator`?

When balanced splitting is awkward or you mainly need to implement `tryAdvance()`, extend `Spliterators.AbstractSpliterator<T>`.

Illustrative example:

~~~java
Iterator<String> iterator = obtainIterator();

Spliterator<String> spliterator =
    new Spliterators.AbstractSpliterator<String>(
        Long.MAX_VALUE,
        Spliterator.ORDERED | Spliterator.NONNULL) {

        @Override
        public boolean tryAdvance(
                Consumer<? super String> action) {
            Objects.requireNonNull(action, "action");

            if (!iterator.hasNext()) {
                return false;
            }

            action.accept(iterator.next());
            return true;
        }
    };
~~~

`AbstractSpliterator` already supplies a default `trySplit()` enabling limited parallelism. It is a practical starting point when custom splitting is hard.

However, the default implementation does not replace a structure-aware splitting algorithm. If a source splits cleanly by index, range, or partition key, a dedicated `Spliterator` with balanced `trySplit()` is usually more predictable and faster.

### Which implementation approach should you choose?

| Source | Preferred Approach |
| --- | --- |
| Standard `Collection` | Use `source.spliterator()` |
| Array | Use `Arrays.spliterator()` |
| `Iterator`, unknown size | `Spliterators.spliteratorUnknownSize()` |
| `Iterator`, exact known size | `Spliterators.spliterator(iterator, size, flags)` |
| Only `tryAdvance` needed, hard to split | `Spliterators.AbstractSpliterator` |
| Clear index/range source | Custom `Spliterator` splitting at midpoint |
| Primitive `int`/`long`/`double` | `Spliterator.OfInt`/`OfLong`/`OfDouble` |
| Mutable source needing late acquisition | `StreamSupport.stream(Supplier, flags, parallel)` |

Do not hand-write a `Spliterator` if a built-in adapter already fits the source accurately. Custom implementations pay off when you need specialized traversal, metadata, late binding, or custom partitioning.

## 10. Parallel Streams: A Good `Spliterator` Is Necessary but Not Sufficient

Parallel streams can fan work across branches, yet actual speedup depends on several factors:

- Does `trySplit()` produce balanced partitions?
- Is splitting cheaper than per-element work?
- Does each element involve enough computation to offset scheduling overhead?
- Is the source blocked on I/O or locks?
- Are pipeline operations stateless and non-interfering?
- Is the reduction associative so partial results merge validly?

An unsplittable `Spliterator` still works fine with sequential Streams. When running in parallel, if `trySplit()` repeatedly returns `null`, little parallel execution occurs.

### Balanced partitioning

Given 1,000,000 elements, splitting into two halves of 500,000 is far better than splitting into 999,999 and 1. If every split has to scan the whole dataset to find a split point, splitting overhead can exceed parallel gains.

Index-addressable sources fit naturally:

- arrays: split index ranges;
- ranges: split at midpoint;
- balanced trees: split by subtree;
- partitioned data: split along independent partitions.

One-way streams or sockets may be unsplittable. Parallel streams cannot automatically turn sequential I/O into parallel I/O.

### Encounter order and terminal operations

If a `Spliterator` declares `ORDERED`, Streams preserve encounter order for order-sensitive operations. However, `forEach()` on a parallel stream does not guarantee execution order.

When output must follow source encounter order, use `forEachOrdered()` or a terminal operation/collector that preserves order. In the example, `collect(Collectors.toList())` on an ordered stream produces a list in encounter order.

### Reductions must fit parallel execution

Summation, `min`, `max`, and associative combinations split and merge cleanly. Accumulators with side effects or order-dependent combining can yield different results in parallel.

Never mutate a shared `ArrayList` in parallel `forEach` without proper synchronization. Prefer collectors built for reduction, or per-branch accumulators.

## 11. Primitive Specialization to Avoid Boxing

For `int`, `long`, or `double` sources, prefer:

- `Spliterator.OfInt` with `IntConsumer`;
- `Spliterator.OfLong` with `LongConsumer`;
- `Spliterator.OfDouble` with `DoubleConsumer`.

And construct the corresponding stream via:

- `StreamSupport.intStream(...)`;
- `StreamSupport.longStream(...)`;
- `StreamSupport.doubleStream(...)`.

Using `Spliterator<Integer>` over millions of numbers incurs boxing/unboxing per element. Primitive specialization avoids that traversal overhead. That is why Example 1 implements `Spliterator.OfInt`.

For object types like `Order`, `Customer`, or `Event`, `Spliterator<T>` is natural; do not force object models into primitives.

## 12. Resource Management for File, Socket, or Cursor Sources

`Spliterator` does not extend `AutoCloseable`. If it reads from a `BufferedReader`, file, socket, or database cursor, completing traversal does not automatically close the underlying resource.

Attach cleanup to the `Stream` via `onClose()`:

~~~java
Stream<String> stream =
    StreamSupport.stream(spliterator, false)
        .onClose(() -> closeSource());

try (Stream<String> managed = stream) {
    managed.forEach(this::process);
}
~~~

`closeSource()` must close the resource and handle checked exceptions properly. If backed by a reader or database cursor, you can also let the resource-owning component manage it directly with `try-with-resources`.

Never open a connection/file per `tryAdvance()` and leave it unclosed. Never leave resources open indefinitely if short-circuiting terminal operations like `findFirst()` or `limit()` stop early. Resource cleanup must trigger whether traversal finishes normally or fails with an exception.

## 13. Testing a `Spliterator` Before Putting It in a `Stream`

A custom `Spliterator` should be tested directly before testing full pipelines.

### Sequential traversal tests

- `tryAdvance()` returns the next element accurately.
- After the last element, `tryAdvance()` returns `false`.
- `forEachRemaining()` processes only the remaining elements.
- No elements are duplicated or skipped.

### Splitting tests

- `trySplit()` returns `null` when too few elements remain to split.
- Prefix and remainder do not overlap.
- Combining both parts reconstructs the full dataset.
- If `ORDERED`, prefix strictly precedes remainder.
- Sum of `estimateSize()` of all parts equals the pre-split size when `SUBSIZED`.
- Repeated splitting eventually terminates.

### Characteristics tests

- `SIZED` only when size is exact.
- `SUBSIZED` only when every split has an exact size.
- `SORTED` provides the matching comparator.
- `NONNULL`, `DISTINCT`, `IMMUTABLE`, and `CONCURRENT` accurately reflect the source.
- Never add flags merely hoping the Stream optimizes faster.

### Stream tests

Run the identical operation on sequential and parallel streams:

~~~java
long sequentialCount = StreamSupport
    .stream(createSpliterator(), false)
    .filter(this::matches)
    .count();

long parallelCount = StreamSupport
    .stream(createSpliterator(), true)
    .filter(this::matches)
    .count();
~~~

For deterministic operations without interference, results must match. Construct a fresh `Spliterator` per pipeline because each `Spliterator` serves one bulk traversal.

Never test concurrency with `Thread.sleep()`. When coordinating timing across threads, use `CountDownLatch`, barriers, or proper synchronization primitives.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `tryAdvance()` fails to advance cursor | Yields the same element forever | Consume each element exactly once |
| `trySplit()` returns overlapping ranges | Duplicate elements in stream | Split prefix and remainder disjointly |
| Skipping an element at the midpoint | Missing results | Define inclusive/exclusive bounds clearly |
| `ORDERED` yet split does not return prefix | Violates encounter order | Return strict prefix on split |
| `SIZED` with inaccurate `estimateSize` | Stream may mis-optimize | Declare `SIZED` only when exact |
| Declaring `SUBSIZED` when sub-splits are inexact | Breaks child-size assumptions | Verify every split and recursive split |
| `SORTED` with wrong comparator | Broken sort semantics | Return exact comparator or omit `SORTED` |
| Declaring `NONNULL` for nullable source | Stream may optimize unsafely | Declare only when guaranteed |
| Declaring `IMMUTABLE` on mutable list | Interference not accounted for | Use late binding/fail-fast or immutable source |
| Using `CONCURRENT` for multi-threaded reads | Confuses read concurrency with concurrent mutation | Declare only when concurrent mutation is supported |
| Severely unbalanced splits | Slow parallel streams | Split evenly by range/partition |
| `trySplit()` scans entire source every call | Split cost exceeds benefit | Split by index/metadata if available |
| Using unknown-size iterator for large parallel workloads | Poor splitting and sizing | Implement a structure-aware `Spliterator` |
| Sharing one `Spliterator` across threads | Cursor races, lost/duplicated items | One thread per instance at a time |
| Modifying source while Stream runs | `CME` or undefined behavior | Avoid interference; use concurrent sources where suitable |
| Reusing a Stream after a terminal operation | `IllegalStateException` or invalid state | Create a new Stream from the source |
| Not closing resource-backed streams | File/socket/cursor leaks | Attach `onClose` and use `try-with-resources` |
| Boxing large primitive streams | Extra allocations/CPU | Use `OfInt`/`OfLong`/`OfDouble` |
| Assuming parallel is always faster | Overhead can outweigh work | Benchmark with realistic data and workloads |

## 15. Practice Exercises with Answers

### Exercise 1 — Purpose of `Spliterator`

**Prompt:** What key capability distinguishes `Spliterator` from `Iterator`?

**Answer:** `Spliterator` provides `trySplit()` to partition remaining elements, in addition to element-by-element traversal. This enables parallel streams.

### Exercise 2 — `tryAdvance`

**Prompt:** When no elements remain, what must `tryAdvance()` return?

**Answer:** `false`. If an element exists, `action` receives one element and the method returns `true`.

### Exercise 3 — `trySplit`

**Prompt:** An `ORDERED` source has encounter order `[A, B, C, D]`. If `trySplit()` returns `[C, D]`, is that valid?

**Answer:** No under the `ORDERED` prefix contract. The returned slice must be a strict prefix, such as `[A, B]`.

### Exercise 4 — Sizing

**Prompt:** `estimateSize()` returns an approximate guess. May `SIZED` be declared?

**Answer:** No. `SIZED` requires an exact count.

### Exercise 5 — `SUBSIZED`

**Prompt:** A `Spliterator` declares `SIZED`. Must it also declare `SUBSIZED`?

**Answer:** No. `SUBSIZED` additionally requires every child `Spliterator` produced by splitting to know its exact size.

### Exercise 6 — `SORTED`

**Prompt:** A `Spliterator` holds integers in natural ascending order. What does `getComparator()` return when `SORTED` is declared?

**Answer:** `null`, indicating natural ordering.

### Exercise 7 — Primitives

**Prompt:** A source produces millions of `int`s. Should you implement `Spliterator<Integer>` or `OfInt`?

**Answer:** `OfInt` avoids boxing overhead along the primitive traversal path.

### Exercise 8 — Unknown-size iterator

**Prompt:** An `Iterator` has an unknown element count. Which built-in adapter fits?

**Answer:** `Spliterators.spliteratorUnknownSize(iterator, characteristics)`.

### Exercise 9 — Late binding

**Prompt:** You want to acquire the `Spliterator` only when the terminal operation starts. Which factory do you use?

**Answer:** `StreamSupport.stream(Supplier, characteristics, parallel)`.

### Exercise 10 — Source interference

**Prompt:** Can you add elements to an `ArrayList` while a parallel stream is traversing it?

**Answer:** No. Non-concurrent mutable sources must not be structurally modified during traversal.

### Exercise 11 — Thread safety

**Prompt:** Can two threads call `tryAdvance()` concurrently on the same `Spliterator`?

**Answer:** No. Each instance must be used by only one thread at a time. Split via `trySplit()` and hand child instances to other threads.

### Exercise 12 — Parallel ordering

**Prompt:** Does `forEach()` on a parallel stream guarantee encounter order?

**Answer:** No. When encounter-order processing is needed, use `forEachOrdered()` or an order-preserving collector.

### Exercise 13 — `AbstractSpliterator`

**Prompt:** When is `AbstractSpliterator` useful?

**Answer:** When you can implement `tryAdvance()` easily while custom splitting is hard; its default implementation offers limited splitting.

### Exercise 14 — Resources

**Prompt:** Does a file-reading `Spliterator` close its `BufferedReader` automatically when the stream ends?

**Answer:** No. Attach cleanup with `onClose()` and close the `Stream` with `try-with-resources`, or let the resource owner manage it.

### Exercise 15 — Parallel performance

**Prompt:** `trySplit()` splits accurately into two halves, yet splitting is very slow. Will a parallel stream necessarily be faster?

**Answer:** No. Splitting overhead, scheduling, and imbalance can outweigh parallel speedups. Measure on realistic workloads.

## 16. Self-Assessment Questions

**1.** Which package contains `Spliterator`? — `java.util`.

**2.** Which package contains `StreamSupport`? — `java.util.stream`.

**3.** Which method consumes one element? — `tryAdvance()`.

**4.** Which method partitions the source? — `trySplit()`.

**5.** When unsplittable, what does `trySplit()` return? — `null`.

**6.** What does `estimateSize()` represent? — Estimated count of remaining elements.

**7.** What does `SIZED` mean? — Exact remaining size is known.

**8.** What does `SUBSIZED` mean? — Every recursively split part also knows its exact size.

**9.** What does `ORDERED` require on split? — Returned slice is a strict prefix.

**10.** What comparator does `SORTED` with natural ordering return? — `null`.

**11.** What does `NONNULL` guarantee? — No `null` elements.

**12.** What does `IMMUTABLE` describe? — The source structure cannot change.

**13.** What does `CONCURRENT` mean? — The source supports concurrent updates per contract.

**14.** Is a `Spliterator` thread-safe by default? — No.

**15.** Which API creates a `Stream` from a `Spliterator`? — `StreamSupport.stream()`.

**16.** Which API is for an `int` source? — `StreamSupport.intStream()`.

**17.** Adapter for an unknown-size `Iterator`? — `Spliterators.spliteratorUnknownSize()`.

**18.** Which factory supports late binding? — `StreamSupport.stream(Supplier, characteristics, parallel)`.

**19.** Can a `Stream` execute multiple terminal operations? — No; create a new stream for a new traversal.

**20.** Does `Spliterator` close files or sockets automatically? — No; resources must be managed explicitly.

## Official Documentation

- [Java SE 8 — Spliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterator.html) — contracts for `tryAdvance`, `trySplit`, `estimateSize`, characteristics, and primitive specializations.
- [Java SE 8 — StreamSupport](https://docs.oracle.com/javase/8/docs/api/java/util/stream/StreamSupport.html) — creating `Stream`/`IntStream` from a `Spliterator` or `Supplier`.
- [Java SE 8 — Spliterators](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterators.html) — adapters for `Collection`, `Iterator`, unknown size, and `AbstractSpliterator`.
- [Java SE 8 — Spliterators.AbstractSpliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterators.AbstractSpliterator.html) — support for implementing `tryAdvance` with limited splitting.
- [Java SE 8 — Stream package](https://docs.oracle.com/javase/8/docs/api/java/util/stream/package-summary.html) — sources, pipelines, laziness, sequential and parallel semantics.
- [Java SE 26 — Spliterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html) — confirms `Spliterator` contracts remain current.
- [Java SE 26 — StreamSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/StreamSupport.html) — `Stream` factories from `Spliterator` and `Supplier` in current JDKs.

**Key takeaway:** `Spliterator` is the source traversal and partitioning contract; `StreamSupport` bridges that contract to the Stream API. `tryAdvance()` consumes one element, `trySplit()` splits remaining elements without overlap, `estimateSize()` must be exact when `SIZED` is declared, and characteristics must be declared only when guaranteed by the source. For index/range-splittable sources, prefer balanced splits; for `Iterator`s, use built-in adapters when sufficient. Use `Supplier`-based `StreamSupport` to late-bind mutable sources before traversal starts, avoid mutating sources during traversal, and use `OfInt`/`OfLong`/`OfDouble` for primitives. Parallelism helps only when both splitting and per-element processing are genuinely efficient.
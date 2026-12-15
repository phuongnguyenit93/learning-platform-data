# Spliterator.trySplit and Source Splitting Strategies in Java Stream

## 1. Lesson Objectives

`Spliterator<T>` is an interface that both **traverses** and **partitions** a data source in the Java Stream API. It was introduced in Java 8 and remains in active use. While `Iterator` mainly retrieves the next element, `Spliterator` adds the ability to split unconsumed data into another `Spliterator` via `trySplit()`. That partitioning capability is a foundation for parallel processing.

This lesson focuses directly on `trySplit` and **how to choose a source splitting strategy**. By the end of the lesson, you should understand:

1. What `trySplit()` returns, how it modifies the original spliterator, and when it returns `null`.
2. Why `ORDERED` forces the split-off branch to be a **strict prefix**, whereas unordered sources have no prefix requirement.
3. How to ensure **no elements are lost or duplicated**, that split parts are disjoint, and that size estimates are valid.
4. When index-based halving is effective; when to split by batch, by node/subtree, or not split at all.
5. The roles of `SIZED`, `SUBSIZED`, `estimateSize()`, and `characteristics()` during partitioning.
6. Building a contract-compliant custom `Spliterator.OfInt` and using it with `StreamSupport.intStream` in sequential and parallel modes.
7. Testing empty, single-element, multi-level splits, and large datasets, while avoiding common implementation pitfalls.

**Version:** The Spliterator/StreamSupport interfaces and `trySplit` method remain current APIs. Complete programs use **Java 17+** for `List.of` and `Stream.toList()`, without using deprecated APIs.

## 2. Spliterator and the Three Core Operations

For `Spliterator<T>`, the primary methods for traversing and splitting are:

| Method | Role | Key point to remember |
| --- | --- | --- |
| `boolean tryAdvance(Consumer<? super T> action)` | Consumes at most one remaining element, invokes `action`, returns `true` if one existed | `false` means exhausted |
| `void forEachRemaining(Consumer<? super T> action)` | Consumes all remaining elements | Preserves encounter order when `ORDERED` |
| `Spliterator<T> trySplit()` | Splits off part of the unconsumed elements into a new spliterator | Returns a new spliterator or `null` |
| `long estimateSize()` | Estimates the number of **remaining** elements | May be exact, an estimate, or `Long.MAX_VALUE` |
| `int characteristics()` | Reports source and traversal characteristics | Must be honest, not “optimistically declared” to gain optimizations |

`Spliterator.OfInt`, `OfLong`, and `OfDouble` are primitive variants. They provide `tryAdvance` overloads accepting `IntConsumer`, `LongConsumer`, and `DoubleConsumer` to avoid unnecessary boxing.

**Important mental model:** A Spliterator represents **unconsumed elements**, not a collection that can be reread at will. `tryAdvance`, `forEachRemaining`, and `trySplit` mutate the remaining work range. Never write code assuming the same Spliterator can be “reset”.

## 3. The Contract of `trySplit()`

Example of a source with encounter order:

```text
Untraversed source: [1, 2, 3, 4, 5, 6, 7, 8]
                    └──────── Spliterator S ────────┘

Spliterator P = S.trySplit()

P (returned)    : [1, 2, 3, 4]   // prefix part
S (after split) : [5, 6, 7, 8]   // remaining part

Traverse P then S: [1, 2, 3, 4, 5, 6, 7, 8]
```

If `trySplit()` returns non-null, **the elements managed by the returned spliterator no longer belong to the original spliterator**. Two spliterators must never traverse the same element, nor may any element be dropped.

### 3.1. Rules guaranteed by the API

1. **Returning `null` is valid:** no elements remain, too few elements, unsplittable, splitting overhead is unwarranted, specialized source, or after partial consumption. There is no contract forcing every call to split.
2. **`ORDERED` ⇒ strict prefix:** if the spliterator has the `ORDERED` characteristic, the returned branch must cover a **contiguous leading prefix in encounter order** of the remaining region; the original spliterator retains the trailing part.
3. **Without `ORDERED`:** it may return another subset of elements, not necessarily a prefix, as long as it cleanly partitions the untraversed elements.
4. **Termination on finite sources:** repeated `trySplit()` calls on sub-parts must eventually terminate with `null`; never generate infinitely many spliterators carrying the same data.
5. **Size estimation:** for a non-null split, the estimated size **before split** must be greater than or equal to the estimated size of each branch **after split**. If `SUBSIZED` is present, the pre-split size must equal the **sum of sizes** of the two post-split branches.

Note: **`trySplit()` does not execute in parallel on its own**. It only produces a separate piece of work. The caller, such as the Stream framework, decides whether to hand those two parts to different tasks.

### 3.2. Ordered vs. unordered sources

- For `ArrayList`, arrays, or ordered index ranges, encounter order must be preserved if `ORDERED` is declared. Index-based splitters typically return the first half and retain the second half.
- For a source whose encounter order is undefined, such as an unordered set model, partitioning along internal structure can be valid without maintaining a prefix. **Do not declare `ORDERED`** when you cannot satisfy it.
- Even when tasks run in parallel, an order-sensitive terminal operation like `forEachOrdered` must still honor the encounter order contract if the source is ordered.

**Do not confuse:** you can split a source in parallel and still **preserve output order** when the terminal operation promises it. Conversely, `forEach` on a parallel stream does not promise action invocation order; do not use log print order as a correctness criterion.

## 4. Balanced Source Splitting: Left-Half / Right-Half Strategy

When a source supports O(1) positional access — such as an array or array slice — a simple and usually effective strategy is **splitting at the midpoint**.

Each Spliterator holds:

- `array`: shared source array for **reading**, without copying during splits.
- `index`: index of the next unread element from the start of the remaining slice.
- `fence`: exclusive upper bound index, fixed for that spliterator.

For the range `[index, fence)`, compute:

```java
int lo = index;
int mid = lo + (fence - lo) / 2;
if (mid <= lo) {
    return null;
}
index = mid; // original spliterator keeps [mid, fence)
return new IntSlice(array, lo, mid); // new branch keeps [lo, mid)
```

This is an **excerpt** from the full class in section 8; it is not a standalone Java method.

Using `lo + (fence - lo)/2` instead of `(lo + fence)/2` avoids adding two large indices and causing `int` overflow. With `fence - lo` as the remaining element count:

- `0` or `1`: `mid <= lo`, returns `null`.
- `2`: returns one element, keeps one element.
- `8`: returns four elements, keeps four elements.
- `9`: returns four elements, keeps five elements.

The complexity of `trySplit` this way is **O(1)** for the partitioning step: it only allocates an object describing the slice, **without copying array contents**. Actual data traversal cost is spread across subsequent tasks.

### 4.1. Recursive splitting

```text
[1 2 3 4 5 6 7 8]                   S
       /        \
[1 2 3 4]          [5 6 7 8]        returned branch / original branch
   /   \
[1 2]  [3 4]                        further trySplit on left branch
```

Each branch is a disjoint region. A test plan can concatenate in order **prefix of prefix**, remainder of prefix, then suffix, to verify every element appears exactly once. The Stream framework may choose a different task orchestration order; partitioning and data processing must still uphold the contract.

### 4.2. Why not always split down to a single element?

A Spliterator can split down to individual elements and remain semantically correct, but tiny tasks create excessive overhead. Frameworks usually weigh source size and execution environment to decide how many splits to make. If you write a custom fork/join algorithm, you can set a **sequential processing threshold** based on actual per-element cost. There is no single threshold number right for every application.

The `trySplit` method **is allowed to return `null` early** for efficiency; however, returning `null` too early on a large source can limit parallel gains. Never turn `trySplit` into an operation that copies the entire data slice just to “split evenly”.

## 5. `estimateSize`, `SIZED`, and `SUBSIZED`

`estimateSize()` reports the **unconsumed** size, not the collection's initial element count. It helps clients decide when to split further.

Midpoint split example:

```text
Before split:
    S.estimateSize() = 8

After split:
    P.estimateSize() = 4
    S.estimateSize() = 4

Because of SUBSIZED:
    8 = 4 + 4
```

Related characteristics:

| Characteristic | Standard meaning | How it applies in the example |
| --- | --- | --- |
| `SIZED` | Size can be determined accurately assuming no out-of-contract source interference | `fence - index` is exact for an array slice |
| `SUBSIZED` | Every Spliterator split directly/indirectly also has `SIZED` and `SUBSIZED`; on split, child sizes sum to pre-split size | Array slice always knows both bounds |
| Without `SIZED` | Estimate may be inaccurate or `Long.MAX_VALUE` | Iterator of unknown size |
| `getExactSizeIfKnown()` | Returns `estimateSize` if `SIZED`; otherwise returns `-1` | Can be checked upfront at the source |

**Honesty condition:** If a source is modified during traversal, you can no longer assert size or order under the old assumptions. For dynamic sources whose true element count is unknown, do not arbitrarily attach `SIZED` or `SUBSIZED`.

Note: a spliterator that is `SIZED` at the root is **not necessarily** `SUBSIZED` — for instance, a tree structure whose overall node count is known while the exact size of each subtree is not. Only attach `SUBSIZED` when every further-split branch also maintains an exact size per contract.

## 6. Other Characteristics Affecting Splitting Strategy

| Characteristic | When to declare | Important consequence |
| --- | --- | --- |
| `ORDERED` | Source truly has an encounter order | `trySplit` returns a strict prefix |
| `DISTINCT` | Elements are guaranteed distinct under appropriate equality | Not valid merely because current sample data happens to have no duplicates |
| `SORTED` | Source is traversed in a promised comparison order | Must guarantee proper comparator and related conditions |
| `NONNULL` | Source cannot contain `null` elements | Primitive `OfInt` cannot contain null |
| `IMMUTABLE` | Structural interference cannot occur per source semantics | Do not set merely because we **intend** not to mutate the array |
| `CONCURRENT` | Source has a suitable concurrent modification policy | Must not be used to artificially “enable parallelism” |
| `SIZED` | Exact size per contract | Assists planning |
| `SUBSIZED` | Exact sizes for all sub-parts, preserved across splits | Assists predictable partitioning |

For `IntSlice` using a regular `int[]`, the declared characteristics are:

```java
return ORDERED | SIZED | SUBSIZED | NONNULL;
```

Do not declare `SORTED` because numbers in the array might not be sorted. Do not declare `DISTINCT` because elements may repeat. Do not declare `IMMUTABLE` because Java arrays can be mutated. Do not declare `CONCURRENT` because this class has mutable `index` and is not designed for multiple threads calling into **a single instance**.

Multiple workers using **separately split Spliterators** does not mean the initial Spliterator is thread-safe. By Java's contract, a Spliterator is generally **not required to be thread-safe**; parallel processing code must manage ownership or hand off branches so no single instance is used concurrently.

## 7. Choosing a Splitting Strategy by Source Structure

### 7.1. Arrays, index ranges, and random-access structures

**Preferred:** split at the midpoint, creating two disjoint index slices.

- Split cost is typically O(1), with no element copying.
- Easy to preserve encounter order by returning the first half.
- Easy to know exact sizes for `SIZED`, `SUBSIZED`.
- Works well when per-element computation cost is relatively uniform.

For an `int[]` source, **in regular applications, prefer the built-in `Arrays.spliterator(array)` or `Arrays.stream(array).parallel()`**. Implement your own only when you need specialized control over the source, slice bounds, or traversal.

### 7.2. Collections with iterators or linked lists

When splitting an iterator without random access, jumping to the midpoint may require traversing many elements. **Do not automatically copy the entire remaining collection into an array** on every `trySplit`, as partitioning cost can overwhelm actual processing.

A suitable strategy is **batch splitting**:

1. Pull a bounded batch of elements from the iterator into a new buffer.
2. Return a spliterator traversing that buffer.
3. Keep the iterator and remaining untraversed elements in the original spliterator.
4. Tune batch size to data volume and task dispatch overhead, stopping when exhausted.

The JDK already provides utilities such as `Spliterators.spliteratorUnknownSize(iterator, characteristics)` and `Spliterators.AbstractSpliterator` / `AbstractIntSpliterator` for hard-to-partition sources. These helpers may enable **limited** parallelism without guaranteeing perfect halving.

For an iterator of unknown size, **do not attach `SIZED`** to fake exactness. Declare only characteristics provable from the source.

### 7.3. Trees, tries, or subtree-based structures

One option is splitting by independent node or subtree:

- If each subtree has sufficient work and splits cheaply, splitting can be very fast.
- If the tree is skewed, splitting “one left branch / remainder” can produce severely unbalanced workloads.
- If total size is known without knowing each subtree's exact size, you can declare `SIZED` at the root **without `SUBSIZED`**.
- If the source has a specific traversal order (e.g., inorder), you must ensure the returned part is an appropriate prefix; never hand out an arbitrary middle subtree while still declaring `ORDERED`.

### 7.4. I/O, cursors, network streams, or hard-to-split sources

If a cursor can only be read sequentially, splitting may be very expensive or infeasible. A **non-splitting** Spliterator can still traverse properly. Return `null` instead of creating multiple objects contending on a single cursor.

Do not assume `parallelStream()` will speed up such an I/O source. If each task needs its own connection/cursor, partitioning design must account for resources, backpressure, error handling, and resource-closing policies. The Stream API does not handle those requirements automatically.

### 7.5. Uneven per-element work

Splitting element counts in half does not necessarily split **computation time** in half. If elements vary widely in cost, consider:

- Peeling off heavy work units using actual cost estimates if available.
- Designing smaller branches for high-cost regions.
- Reducing split/merge overhead; measuring throughput and load skew rather than just element counts.

However, never break the `ORDERED` or `SUBSIZED` contract to optimize. If a declared characteristic can no longer be upheld, fix the strategy or drop the characteristic that no longer holds.

## 8. Complete Java 17+ Program: Index-Halving `Spliterator.OfInt`

The following program implements `Spliterator.OfInt` over `int[]` to fully illustrate the `trySplit` contract. The array is assumed **not to be modified during traversal**. In real production code, `Arrays.spliterator` already handles standard array scenarios, so there is no need to write this class just to traverse an `int[]`.

Create file **`SplitStrategyDemo.java`**:

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class SplitStrategyDemo {
    static final class IntSlice implements Spliterator.OfInt {
        private final int[] array;
        private int index;
        private final int fence;

        IntSlice(int[] array, int origin, int fence) {
            this.array = Objects.requireNonNull(array);
            Objects.checkFromToIndex(origin, fence, array.length);
            this.index = origin;
            this.fence = fence;
        }

        @Override
        public OfInt trySplit() {
            int lo = index;
            int mid = lo + (fence - lo) / 2;
            if (mid <= lo) {
                return null;
            }
            index = mid;
            return new IntSlice(array, lo, mid);
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action);
            if (index >= fence) {
                return false;
            }
            action.accept(array[index++]);
            return true;
        }

        @Override
        public void forEachRemaining(IntConsumer action) {
            Objects.requireNonNull(action);
            while (index < fence) {
                action.accept(array[index++]);
            }
        }

        @Override
        public long estimateSize() {
            return fence - index;
        }

        @Override
        public int characteristics() {
            return ORDERED | SIZED | SUBSIZED | NONNULL;
        }
    }

    static void require(boolean okay, String reason) {
        if (!okay) {
            throw new AssertionError(reason);
        }
    }

    public static void main(String[] args) {
        int[] data = IntStream.rangeClosed(1, 8).toArray();
        IntSlice root = new IntSlice(data, 0, data.length);

        long originalSize = root.getExactSizeIfKnown();
        Spliterator.OfInt prefix = root.trySplit();
        require(prefix != null, "Split required for 8 elements");

        long leftSize = prefix.estimateSize();
        long rightSize = root.estimateSize();
        List<Integer> left = StreamSupport.intStream(prefix, false)
                .boxed().toList();
        List<Integer> right = StreamSupport.intStream(root, false)
                .boxed().toList();

        require(left.equals(List.of(1, 2, 3, 4)), "Ordered prefix");
        require(right.equals(List.of(5, 6, 7, 8)), "Ordered suffix");
        require(leftSize + rightSize == originalSize, "SUBSIZED sizes");

        System.out.println("sizeBefore=" + originalSize);
        System.out.println("splitSizes=" + leftSize + "+" + rightSize);
        System.out.println("prefix=" + left);
        System.out.println("suffix=" + right);

        // Further split an already split branch and merge remaining parts.
        IntSlice nested = new IntSlice(data, 0, data.length);
        Spliterator.OfInt half = nested.trySplit();
        Spliterator.OfInt quarter = half.trySplit();

        int[] merged = IntStream.concat(
                IntStream.concat(
                        StreamSupport.intStream(quarter, false),
                        StreamSupport.intStream(half, false)),
                StreamSupport.intStream(nested, false)
        ).toArray();
        require(Arrays.equals(data, merged), "Recursive coverage");
        System.out.println("recursiveCoverage=true");

        // Empty and single-element sources do not need splitting.
        IntSlice empty = new IntSlice(new int[0], 0, 0);
        IntSlice single = new IntSlice(new int[]{42}, 0, 1);
        boolean emptyNoSplit = empty.trySplit() == null;
        boolean oneNoSplit = single.trySplit() == null;

        int[] holder = new int[1];
        boolean consumed = single.tryAdvance(
                (IntConsumer) x -> holder[0] = x);
        boolean exhausted = !single.tryAdvance(
                (IntConsumer) x -> {});

        require(emptyNoSplit && oneNoSplit && consumed
                && holder[0] == 42 && exhausted, "Empty/single");

        System.out.println("emptyNoSplit=" + emptyNoSplit);
        System.out.println("singleNoSplit=" + oneNoSplit);
        System.out.println("singleAdvance=" + holder[0]
                + ", exhausted=" + exhausted);

        // Use a fresh source for each terminal operation.
        int[] large = IntStream.rangeClosed(1, 10_000).toArray();
        long seq = StreamSupport.intStream(
                new IntSlice(large, 0, large.length), false)
                .asLongStream().sum();
        long par = StreamSupport.intStream(
                new IntSlice(large, 0, large.length), true)
                .asLongStream().sum();

        require(seq == 50_005_000L && par == seq,
                "Sequential/parallel sum");
        System.out.println("sequentialSum=" + seq);
        System.out.println("parallelSum=" + par);

        IntSlice inspect = new IntSlice(data, 0, data.length);
        boolean validCharacteristics = inspect.hasCharacteristics(
                Spliterator.ORDERED | Spliterator.SIZED
                | Spliterator.SUBSIZED | Spliterator.NONNULL);
        require(validCharacteristics, "Characteristics");
        System.out.println("validCharacteristics="
                + validCharacteristics);
        System.out.println("ALL TESTS PASSED");
    }
}
```

Use JDK 17 or higher:

```bash
javac SplitStrategyDemo.java
java SplitStrategyDemo
```

**Exact expected stdout:**

```text
sizeBefore=8
splitSizes=4+4
prefix=[1, 2, 3, 4]
suffix=[5, 6, 7, 8]
recursiveCoverage=true
emptyNoSplit=true
singleNoSplit=true
singleAdvance=42, exhausted=true
sequentialSum=50005000
parallelSum=50005000
validCharacteristics=true
ALL TESTS PASSED
```

### 8.1. Analyzing return types and data partitions

- `IntSlice implements Spliterator.OfInt`: each input element is a primitive `int`, using `IntConsumer` for `tryAdvance`/`forEachRemaining`.
- `new IntSlice(array, lo, mid)`: the returned branch manages **[lo, mid)**.
- After `index = mid`, the original branch keeps only **[mid, fence)**.
- `prefix.estimateSize() + root.estimateSize() == originalSize`: size is conserved for `SUBSIZED`.
- Both branches share a **read-only** reference to the array, while managing disjoint index ranges; because arrays are mutable, the example does not declare `IMMUTABLE`.
- `Objects.checkFromToIndex` validates initialization bounds to prevent out-of-bounds reads.

### 8.2. Why have a dedicated `forEachRemaining`?

`Spliterator.OfInt` has a default `forEachRemaining` implementation based on `tryAdvance`, but an array-traversing class can write a `while` loop to traverse directly more efficiently. Both must follow the same rule of **consuming remaining elements once and in order** if `ORDERED` is declared.

`tryAdvance` invokes `action.accept(array[index++])` when data remains and returns `false` when exhausted. `Objects.requireNonNull(action)` enforces the non-null argument check. You do not need to create a new `Stream` inside `tryAdvance`.

### 8.3. Why create two new `IntSlice` instances when comparing sequential vs. parallel?

A Spliterator object is **consumed** by a terminal operation. Once passed to `StreamSupport.intStream(...).sum()`, you must not reuse that object to compute a second sum.

Therefore the program creates:

```java
new IntSlice(large, 0, large.length)
```

for both pipelines. They read the same unmodified source array, while maintaining separate traversal state.

### 8.4. Parallel mode does not guarantee multiple threads

Passing `true` to `StreamSupport.intStream(spliterator, true)` marks the stream as eligible for parallel execution. It **does not guarantee** each branch runs on a separate thread, does not guarantee faster performance, and does not guarantee a specific number of `trySplit` calls. The `sum` result must still adhere to the mathematical contract and data type range.

In the example, `asLongStream()` is used so the sum does not depend on `int` range limits if the element count is later increased. For 1..10,000, `50_005_000` fits in both `int` and `long`, but `long` offers a wider result contract.

## 9. Manual Splitting vs. Letting Stream Decide

**Manual calls** are usually for testing or implementing custom algorithms:

```java
Spliterator.OfInt first = new IntSlice(data, 0, data.length);
Spliterator.OfInt prefix = first.trySplit();

if (prefix != null) {
    prefix.forEachRemaining((IntConsumer) System.out::println);
}
first.forEachRemaining((IntConsumer) System.out::println);
```

This is an **illustrative snippet in a context** where `IntSlice`, `data`, and imports are declared. With `ORDERED`, this snippet prints in encounter order. However, calling `forEachRemaining` twice like this still **runs sequentially**, creating no parallel tasks.

**Using Stream**:

```java
long sum = StreamSupport.intStream(
        new IntSlice(data, 0, data.length), true)
        .asLongStream()
        .sum();
```

This is an illustrative snippet with `IntSlice` and `data` available. The Stream framework takes responsibility for deciding how many times to call `trySplit`, whom to assign work to, and how to combine results. You only need to ensure `trySplit` satisfies its contract; do **not** manually call `trySplit` and pass each slice into separate `parallelStream()` calls.

For common sources, **prefer built-in Streams**:

```java
long builtIn = Arrays.stream(data).parallel()
        .asLongStream().sum();
```

A custom Spliterator only makes sense when a custom source or reading strategy needs to integrate into the Stream API.

## 10. Properly Testing a Source Splitting Strategy

A good test suite does not merely ask “does `parallel()` run?”, it verifies the partitioning contract independently of thread scheduling.

| Test | Expectation | Bug caught |
| --- | --- | --- |
| Empty source | `estimateSize()==0`; `trySplit()==null`; no elements emitted | Phantom split or garbage data returned |
| Single element | `trySplit()==null`; first `tryAdvance` true, next false | Out-of-bounds read, duplicated element |
| Two elements | Splits into two disjoint branches if strategy allows | Off-by-one |
| Even count (8) | Prefix branch 4, original branch 4 | Wrong midpoint/bounds |
| Odd count (9) | Prefix 4, remaining 5 in example | One element dropped or duplicated |
| Recursive splitting | Traversing all branches in encounter order reconstructs original data | Overlap/gap across multiple levels |
| Sizes with `SUBSIZED` | `before == prefixSize + remainderSize` | Inaccurate size reporting |
| Single-branch traversal | `tryAdvance` decrements `estimateSize` accurately for `SIZED` example | Index state not updated |
| Large source and parallel | Result matches independent oracle | Partitioning bug only exposed under deep splitting |
| Duplicate/negative values | Not skipped, duplicated, or silently reordered | Confusing values with indices |

### 10.1. Comparing against the original dataset

For an ordered source, after a split, traversing **the returned branch then the original branch** must match the untraversed data before the split:

```text
concat(traverse(returnedPrefix), traverse(originalRemainder))
    == originalRemainingSequence
```

For an **unordered** source, order cannot be used for comparison. Instead verify as a **multiset** (values with occurrence counts), not just a `Set` because a `Set` discards duplicate information.

### 10.2. Do not only compare sequential against parallel results

If both pipelines drop the exact same element due to a buggy `tryAdvance`, comparing `seq == parallel` can still pass. Compute an **independent expected value** from known data. In the example, the sum formula `1 + ... + 10_000 = 10_000 × 10_001 / 2 = 50_005_000` serves as an oracle.

### 10.3. Tests should not depend on implementation details

Do not assert thread counts, log print order from `parallel().forEach`, how many times the framework calls `trySplit`, or a specific framework-chosen partitioning threshold. Those are not public functional contracts and can vary across JDKs/machines.

Test **empty, small, skewed, and large cases**, and for a custom Spliterator include **direct** split/traversal tests rather than relying on parallel streams happening to trigger the desired branches.

## 11. Common Mistakes When Implementing `trySplit` Yourself

### 11.1. Returning `this` instead of a child spliterator

**Wrong:** `return this;` from `trySplit()` without independently partitioning the data. When the original branch and returned branch are the same instance, tasks can concurrently mutate `index`, causing duplicates, lost data, or undefined behavior.

**Right:** return a new object managing its own sub-range, updating the original object's remaining range state.

### 11.2. Failing to narrow the original range

**Wrong:** creating `new IntSlice(array, lo, mid)` while forgetting `index = mid` on the original branch. The original branch still reads the full array or old range, causing the prefix to be traversed twice.

**Right:** update the original branch's boundary **before returning** the child and guarantee the two ranges are disjoint.

### 11.3. Returning the second half despite `ORDERED`

**Wrong:** with `ORDERED`, returning `[5,6,7,8]` from `[1..8]` and leaving `[1,2,3,4]` on the original branch. `trySplit()` must return a **strict prefix**, i.e., the first half in the example.

**Right:** return `[lo, mid)`, original branch keeps `[mid, fence)`.

### 11.4. Bad midpoint calculation or missing stopping condition

Miscomputing the midpoint can yield a branch as long as the original source, preventing `trySplit()` from making progress. For finite sources, there must be a stopping point. Check `mid <= lo` or remaining element count before creating a child.

For `int[]`, the formula `lo + (fence-lo)/2` is easy to verify and avoids overflow from adding two large bounds.

### 11.5. Declaring `SUBSIZED` when child sizes are not exact

`SUBSIZED` requires every split-off child spliterator to maintain exact size and the corresponding characteristics. If only an estimated count is known, never falsely report `SUBSIZED`. The framework may optimize based on this declaration and produce contract-violating results when actual counts differ from estimates.

### 11.6. Letting multiple threads operate on the same instance

A spliterator is generally not thread-safe. After `trySplit`, the two branches have separate state; each branch may be assigned to one task. **Never** share the same object with mutable `index` across two threads calling `tryAdvance`/`trySplit` concurrently without proper synchronization design.

### 11.7. Mutating the source during traversal

The array in `IntSlice` can have its contents modified by other code while a Stream is traversing it. The example intentionally **does not declare `IMMUTABLE`**. Treat the source as stable data or create a snapshot when business logic requires it, without relying on behavior under concurrent mutation.

### 11.8. Splitting by copying too much data

Creating `new ArrayList<>(...)` from the entire remainder on every split can drive partitioning cost very high. For indexed sources, only create **two-bound views**. For iterators lacking random access, purposeful small batches are usually more reasonable than repeatedly copying everything.

### 11.9. Confusing “splittable” with “guaranteed faster”

A balanced splitter does not guarantee better speed due to factors like tiny per-element operations, scheduling overhead, locality, cache contention, blocking I/O, and result-merging cost. Only use parallel execution when workloads and benchmarks show benefit.

### 11.10. Reusing a consumed spliterator

Stream terminal operations exhaust the Spliterator. Never pass the same instance to two Streams or attempt to recompute from the beginning. Create a new Spliterator from the original source, or supply a `Supplier<Spliterator<T>>` that produces fresh instances for multi-pass tests.

## 12. Decision Process for a `trySplit` Strategy

<escape>**Step 1 — Identify the source.**</escape> Array or index range? Iterator? Tree? External data stream? Some sources already have standard JDK spliterators; avoid reimplementing unnecessarily.

<escape>**Step 2 — Determine ordering.**</escape> If there is an encounter order, `trySplit` must split off a prefix. If not, declare and treat it honestly as unordered.

<escape>**Step 3 — Determine sizing.**</escape> Are exact sizes known for every part? If so, `SIZED`/`SUBSIZED` under appropriate conditions. Otherwise use estimates and omit unprovable characteristics.

<escape>**Step 4 — Choose the split point.**</escape> Midpoint for index access; batching for iterators; subtrees for trees; return `null` if the source cannot be split efficiently.

<escape>**Step 5 — Verify independence.**</escape> The two child spliterators must not share responsibility for unread elements; do not share an unsynchronized mutable cursor state.

<escape>**Step 6 — Measure real cost.**</escape> Splitting too fine adds overhead; skewed splits can make one worker a bottleneck. Optimize via controlled benchmarks.

<escape>**Step 7 — Test the contract.**</escape> Empty, singleton, even/odd, recursive splitting, sizing, ordering, large source, seq/parallel against an independent oracle.

## 13. Self-Practice Exercises and Answers

**Exercise 1.** An `ORDERED` Spliterator covers `[10,20,30,40,50]`. Can `trySplit` return `[40,50]` and leave `[10,20,30]` in the original branch?

**Answer:** **No.** The returned branch must be a **strict prefix** of the untraversed part. A valid option is returning `[10,20]` and keeping `[30,40,50]`.

**Exercise 2.** An array source of length 9 uses `mid = lo + (fence-lo)/2`; before consuming any elements, what are the sizes of the two branches?

**Answer:** `4` and `5`.

**Exercise 3.** If `SIZED` is present but `SUBSIZED` is absent, are all child branches guaranteed to know their exact size?

**Answer:** **No.** Root `SIZED` does not automatically guarantee child branches have exact sizes. `SUBSIZED` is the promise applying to the entire split tree.

**Exercise 4.** Does `trySplit()` returning `null` mean the source has run out of all elements?

**Answer:** **Not necessarily.** It may simply indicate that splitting should not or cannot happen; the Spliterator can still have elements left to traverse.

**Exercise 5.** Can an `IntSlice` reading an array run in parallel even though `IntSlice` does not have `CONCURRENT`?

**Answer:** **Yes**, provided the framework splits into **separate instances** and the source is not mutated during processing; `CONCURRENT` is not a prerequisite for a Spliterator to support parallelism.

**Exercise 6.** When using `StreamSupport.intStream(new IntSlice(data, 0, data.length), true)`, if you want to verify how many threads Java will create, what thread count should you assert?

**Answer:** **Do not assert a specific count.** That is not a functional contract; test the data and results instead.

**Exercise 7.** A `trySplit` returns non-null for finite data, yet the two branches' sizes do not sum to the pre-split size even though `SUBSIZED` is declared. Is this valid?

**Answer:** **No.** It violates the `SUBSIZED` contract.

## 14. Short Checklist Before Production Use

- [ ] If the JDK already provides a suitable `Arrays.spliterator` or `collection.spliterator()`, prefer using it.
- [ ] `trySplit` returns a **non-overlapping** portion without losing elements, and terminates on finite sources.
- [ ] If `ORDERED`, the returned portion is a **prefix**, not an arbitrary suffix.
- [ ] `estimateSize` reflects **remaining** elements; `SIZED`/`SUBSIZED` are declared only to the level guaranteed.
- [ ] Other characteristics (`SORTED`, `DISTINCT`, `IMMUTABLE`, `CONCURRENT`) are never declared without proof.
- [ ] Post-split data regions/tasks have independent consumption ownership; mutable traversal state is not shared across threads.
- [ ] Strategy matches source type: O(1) halving, batching, subtree, or no splitting.
- [ ] Do not mutate source data mid-traversal; each Stream/Spliterator is consumed once.
- [ ] Test split/traversal directly and test parallel execution against an independent expected oracle.
- [ ] Claim performance improvements only after measuring on realistic workloads.

## Current Official References

- [Oracle JDK 25 — Spliterator: trySplit, ORDERED, SIZED, SUBSIZED, estimation and threading](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html)
- [Oracle JDK 25 — Spliterator.OfInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.OfInt.html)
- [Oracle JDK 25 — Spliterators.AbstractIntSpliterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterators.AbstractIntSpliterator.html)
- [Oracle JDK 25 — Spliterators utility, spliteratorUnknownSize and array spliterators](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterators.html)
- [Oracle JDK 25 — StreamSupport.intStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html)
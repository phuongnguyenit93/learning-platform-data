# Spliterator and Its Relationship with Iterator in Java

## 1. What will you learn from this lesson?

Both `Iterator<E>` and `Spliterator<T>` allow **sequential traversal of elements** from a data source. The most significant difference is that `Spliterator` also has the ability to **split unprocessed data** to support parallel processing algorithms, while also reporting source characteristics such as whether it is ordered or whether the exact size is known.

After this lesson, you will be able to:

- Explain the two traversal contracts and choose the appropriate `Iterator` or `Spliterator`.
- Use `hasNext()/next()`, `tryAdvance(...)`, `forEachRemaining(...)`, and `trySplit()` properly.
- Understand `estimateSize()`, `getExactSizeIfKnown()`, and the `characteristics()` flags.
- Relate `Collection.spliterator()` to `StreamSupport.stream(...)` and parallel streams.
- Convert between `Iterator` and `Spliterator`, and use `Spliterator.OfInt` to avoid boxing.
- Recognize limitations regarding ordering, collection modification, sharing across threads, and common pitfalls when building a custom Spliterator.

`Iterator` is a long-standing Java Collections API, whereas `Spliterator` and Java Streams were introduced in Java 8. **Both remain current APIs**. The standalone examples in this lesson use Java 17+ (`List.of` and `Stream.toList` are modern APIs); the core mechanics of `Spliterator` have existed since Java 8.

## 2. Intuition: element-by-element traversal and splitting work

Suppose a source has six numbers:

```text
Source: [10, 20, 30, 40, 50, 60]

Iterator
    hasNext()?  →  next() → 10
    hasNext()?  →  next() → 20
    ... until exhausted

Spliterator
    tryAdvance(action) → applies action to at most one element
    forEachRemaining(action) → processes all remaining elements
    trySplit() → if possible, splits the untraversed portion into two disjoint regions
```

`Iterator` provides a **pull** protocol: the caller asks whether another element remains (`hasNext`), then retrieves it (`next`). `Spliterator` provides a **push-to-action** protocol: the caller supplies a `Consumer`, and the Spliterator passes the element to the action when `tryAdvance` is called.

`trySplit()` adds **work decomposition** capability. A parallel algorithm can keep splitting portions of data and hand **each separate Spliterator** to a worker. Developers do not need to write `trySplit` themselves when simply using Streams from standard collections: the Stream library already integrates that mechanism.

**Important point:** `Spliterator` is the foundation for Stream implementation; it is **not synonymous** with a Stream and **does not create threads on its own**. Calling `trySplit()` only returns another traversal object if the source supports splitting, while parallel execution is the responsibility of the algorithmic layer above it.

## 3. Comparing the contracts of `Iterator` and `Spliterator`

| Aspect | `Iterator<E>` | `Spliterator<T>` |
| --- | --- | --- |
| Primary goal | Traverse elements one by one | Traverse and optionally split untraversed elements |
| Retrieve one element | `hasNext()` then `next()` | `tryAdvance(Consumer)` |
| Traverse all remaining elements | `forEachRemaining(Consumer)` (since Java 8) | `forEachRemaining(Consumer)` |
| Signaling end of data | `hasNext() == false`; calling `next()` afterward throws `NoSuchElementException` | `tryAdvance(...) == false` |
| Splitting data | No equivalent API in `Iterator` | `trySplit()`, may return `null` |
| Size / characteristics | No direct contract | `estimateSize`, `getExactSizeIfKnown`, `characteristics` |
| Removing elements via traversal object | `remove()` is an **optional operation** | No `remove()` |
| Usage with Stream | Can be adapted via `Spliterators` | Passed directly to `StreamSupport` |
| Parallelism | The API itself does not organize decomposition | Supports decomposition; a Spliterator itself **must not be assumed thread-safe** |

Both are single-pass data consumption mechanisms based on the current traversal position. Once an `Iterator` or `Spliterator` has been exhausted, if you want to traverse the source again, you create a new traversal object (if the source allows); there is no general “reset” API.

`Iterator.remove()` is not supported by every iterator: for example, the iterator of `List.of(...)` does not allow removal. `ListIterator` (which extends `Iterator`) also supports bidirectional traversal and conditional modification; that is a separate feature, not the goal of `Spliterator`.

## 4. Basic traversal: `hasNext()/next()` vs. `tryAdvance()`

Save as `IteratorAndSpliteratorDemo.java`:

```java
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;
import java.util.StringJoiner;

public class IteratorAndSpliteratorDemo {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi");

        Iterator<String> it = names.iterator();
        StringJoiner joined = new StringJoiner(", ");
        while (it.hasNext()) {
            joined.add(it.next());
        }
        System.out.println("Iterator: " + joined);

        Spliterator<String> sp = names.spliterator();
        boolean advanced = sp.tryAdvance(
                name -> System.out.println("first: " + name));
        System.out.println("advanced: " + advanced);

        sp.forEachRemaining(
                name -> System.out.println("rest: " + name));

        boolean hasMore = sp.tryAdvance(
                name -> System.out.println("unexpected: " + name));
        System.out.println("hasMore: " + hasMore);
    }
}
```

Compile and run:

```bash
javac IteratorAndSpliteratorDemo.java
java IteratorAndSpliteratorDemo
```

Exact output:

```text
Iterator: An, Binh, Chi
first: An
advanced: true
rest: Binh
rest: Chi
hasMore: false
```

Explanation:

1. `hasNext()` checks whether any elements remain, and `next()` returns the element; the loop executes three times.
2. `sp.tryAdvance(action)` invokes the action exactly once if an element remains and returns `true`. Because the `List` source has an encounter order, the first element is `An`.
3. `sp.forEachRemaining(action)` processes **the unconsumed portion** — only `Binh` and `Chi` remain.
4. Once exhausted, `tryAdvance` returns `false` and **does not invoke the action**.

`Consumer<? super T>` is a required argument for `tryAdvance` and `forEachRemaining`. Passing `null` throws `NullPointerException`. If the action throws an exception, the exception is propagated to the caller, and according to the `Spliterator` contract, subsequent behavior after an action exception is undefined. Do not rely on being able to “safely continue” from a remaining state.

You can write `Iterator.forEachRemaining(System.out::println)` on an Iterator (this is a default method since Java 8), but it still **does not** add splitting capability or expose size/characteristics like a Spliterator.

## 5. How does `trySplit()` work?

Signature:

```java
Spliterator<T> trySplit();
```

This is an interface signature, not a standalone compilable program.

When successful, `trySplit()` returns a new Spliterator covering **some of the remaining elements**, while the current Spliterator retains the disjoint remainder. If the source has the `ORDERED` characteristic, the returned portion must be a strict **prefix** of the unprocessed elements. An algorithm can pass the two traversal objects to two different tasks.

`trySplit()` is allowed to return `null`, even when elements still remain — for instance, if the source does not support efficient splitting or has already been partially traversed. **Do not assume it always splits 50/50** and do not treat the partition size as a business constraint.

Illustration:

```text
Before: Spliterator A -> [10, 20, 30, 40, 50, 60]

A.trySplit() returns B (if split succeeds):

    B (prefix) -> [10, 20, 30]
    A          -> [40, 50, 60]

After traversing B and A: all six elements, no duplicates.
```

The diagram shows one **illustrative split possibility**, not a guaranteed split ratio. Run the following program to see how combining the parts loses no data without depending on a specific split.

Save `SpliteratorSplitDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Spliterator;

public class SpliteratorSplitDemo {
    public static void main(String[] args) {
        List<Integer> original = List.of(10, 20, 30, 40, 50, 60);

        Spliterator<Integer> remainder = original.spliterator();
        Spliterator<Integer> prefix = remainder.trySplit();

        List<Integer> combined = new ArrayList<>();
        if (prefix != null) {
            prefix.forEachRemaining(combined::add);
        }
        remainder.forEachRemaining(combined::add);

        System.out.println("combined = " + combined);
        System.out.println("complete = " + combined.equals(original));
    }
}
```

```bash
javac SpliteratorSplitDemo.java
java SpliteratorSplitDemo
```

```text
combined = [10, 20, 30, 40, 50, 60]
complete = true
```

In the case where `trySplit() == null`, `remainder` can still traverse all the data. When splitting succeeds, we traverse `prefix` **before** `remainder` to preserve encounter order (since this is an ordered `List` Spliterator). The example uses sequential traversal for easy observation; in a parallel algorithm, two different Spliterators can be processed concurrently, and the results combined according to the algorithm's rules.

Do not invoke split/traverse operations **concurrently on the same Spliterator**. The Spliterator contract does not require the object itself to be thread-safe. `CONCURRENT` (if present) describes the ability to safely modify the **data source** during traversal, not permission for multiple threads to drive the same Spliterator cursor.

## 6. Methods for estimating size

- `long estimateSize()`: estimates the number of remaining elements. When the count is unknown or too expensive to compute, it may return `Long.MAX_VALUE`.
- `long getExactSizeIfKnown()`: if the Spliterator has `SIZED`, returns `estimateSize()` per contract; if not `SIZED`, returns `-1`.
- `boolean hasCharacteristics(int bits)`: checks whether **all** requested flags are present.
- `int characteristics()`: a bitmask combining meaningful source/characteristic flags.

Key point about `SIZED`: before traversal or splitting, the estimate of a Spliterator with this flag must accurately reflect the element count (subject to contract exceptions regarding concurrency sources and after certain operations). `SUBSIZED` guarantees that child Spliterators from `trySplit` also have `SIZED` and `SUBSIZED`. Do not infer that a Spliterator with only `SIZED` will always split into parts whose sizes are known in advance.

Stable example from an integer array Spliterator and from an iterator of unknown length. Save `SpliteratorSizeDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;

public class SpliteratorSizeDemo {
    public static void main(String[] args) {
        Spliterator.OfInt known =
                Arrays.spliterator(new int[] {3, 5, 8});

        System.out.println("ordered = " +
                known.hasCharacteristics(Spliterator.ORDERED));
        System.out.println("sized = " +
                known.hasCharacteristics(Spliterator.SIZED));
        System.out.println("subsized = " +
                known.hasCharacteristics(Spliterator.SUBSIZED));
        System.out.println("exact = " + known.getExactSizeIfKnown());

        Spliterator<Integer> unknown =
                Spliterators.spliteratorUnknownSize(
                        List.of(3, 5, 8).iterator(),
                        Spliterator.ORDERED);
        System.out.println("unknownExact = " +
                unknown.getExactSizeIfKnown());
    }
}
```

```bash
javac SpliteratorSizeDemo.java
java SpliteratorSizeDemo
```

```text
ordered = true
sized = true
subsized = true
exact = 3
unknownExact = -1
```

`Spliterators.spliteratorUnknownSize` does not set `SIZED`/`SUBSIZED` when the input size is unknown in advance. A return value of `-1` from `getExactSizeIfKnown()` is **not** a negative element count; it means the contract does not report an exact size.

## 7. Understanding the eight characteristics properly

`Spliterator` flags describe the source and allow Streams to perform valid optimizations. When writing a custom Spliterator, declare only flags that the implementation truly satisfies.

| Flag | Practical meaning | Misconception to avoid |
| --- | --- | --- |
| `ORDERED` | Has a defined encounter order; `tryAdvance`/`forEachRemaining` follow this order; a returned split is a prefix | Does not mean parallel `forEach` must run actions in order |
| `DISTINCT` | Elements are unique according to `equals` | Does not mean already sorted |
| `SORTED` | Elements are sorted by a comparator or natural order; must also be `ORDERED` | Being `ORDERED` does not mean `SORTED` |
| `SIZED` | Exact element count is known under contract conditions | Does not imply all child Spliterators are `SIZED` |
| `NONNULL` | Contains no `null` elements | Does not imply element objects are immutable |
| `IMMUTABLE` | The source cannot be **structurally** modified during traversal | Does not guarantee fields inside each object cannot mutate |
| `CONCURRENT` | The source supports concurrent modification under a documented policy | Does not guarantee the Spliterator itself is safe for concurrent calls from multiple threads |
| `SUBSIZED` | This Spliterator and all children created via `trySplit` are `SIZED`/`SUBSIZED` | Does not mean the split strategy is always balanced |

`SORTED` ties into `getComparator()`: if `SORTED` with natural ordering, the method typically returns `null`; if a custom comparator is used, it returns that comparator; if not `SORTED`, `getComparator()` throws `IllegalStateException`. Here, `null` means **natural ordering**, not “unknown”, once the Spliterator is declared `SORTED`.

Flags can vary by **source type and implementation**. Do not assume “every `List` is `IMMUTABLE`”, “every `Set` is `SORTED`”, or “a parallel Stream's Spliterator has `CONCURRENT`”. `List.of(...)` does not allow collection modification; however, whenever you need to verify a specific flag for a source type, call `hasCharacteristics(...)` or read the implementation's contract.

Code consequence: if your algorithm genuinely requires ascending data, use `sorted()` or a source with a sorted contract. If you need traversal order in parallel, use a terminal operation that respects encounter order such as `forEachOrdered` or an order-preserving collector; **do not merely check `ORDERED` and then call `forEach`**.

## 8. Relationship between `Spliterator` and Stream

When calling `Collection.stream()` or `parallelStream()`, the library builds a pipeline over the collection's data, using a Spliterator (or equivalent source with appropriate semantics) in its implementation. For a custom source, you can create a Stream from a Spliterator using:

```java
Stream<T> StreamSupport.stream(Spliterator<T> spliterator, boolean parallel)
```

This is an API signature presentation, not a line of code to execute directly. The `parallel` parameter selects the **pipeline mode**: `false` for sequential, `true` for parallel. It does not promise that the call will create threads or run faster; processing only begins upon a terminal operation.

Save `SpliteratorStreamDemo.java`:

```java
import java.util.List;
import java.util.stream.StreamSupport;

public class SpliteratorStreamDemo {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4);

        int sum = StreamSupport
                .stream(numbers.spliterator(), true)
                .mapToInt(Integer::intValue)
                .sum();

        List<Integer> squares = StreamSupport
                .stream(numbers.spliterator(), true)
                .map(n -> n * n)
                .toList();

        System.out.println("sum = " + sum);
        System.out.println("squares = " + squares);
    }
}
```

```bash
javac SpliteratorStreamDemo.java
java SpliteratorStreamDemo
```

```text
sum = 10
squares = [1, 4, 9, 16]
```

`StreamSupport.stream(..., true)` enables a parallel Stream; `sum` is order-independent for these small values; `toList()` preserves the encounter order of an ordered Stream. `Stream.toList()` was introduced in **Java 16** and returns an unmodifiable list; if you need to compile on Java 8, replace `.toList()` with `.collect(Collectors.toList())`.

`StreamSupport` is a low-level utility, mainly intended for library authors or custom data sources. When the source is already a `Collection`, the standard `numbers.stream()` or `numbers.parallelStream()` is shorter and clearer. Working directly with Spliterator is helpful when you need to understand or control how data is fed into a Stream.

**Note:** Once a Spliterator has been passed into a Stream and the Stream has been consumed by a terminal operation, do not reuse that same Spliterator or Stream to launch a new computation. If you need to compute again, obtain a new Spliterator from an existing source.

## 9. Converting `Iterator` to `Spliterator` and vice versa

A legacy source or third-party API may only expose an `Iterator`. In modern Java, use `Spliterators` to create an adapter:

```java
Spliterator<T> Spliterators.spliteratorUnknownSize(
        Iterator<? extends T> iterator,
        int characteristics);

Iterator<T> Spliterators.iterator(Spliterator<? extends T> spliterator);
```

This is a signature description, not a standalone program. The `characteristics` flags must accurately match the **actual source**. `spliteratorUnknownSize` strips `SIZED` and `SUBSIZED` even if the caller passes those flags; do not infer an exact size without evidence.

Save `SpliteratorAdapterDemo.java`:

```java
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.StringJoiner;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

public class SpliteratorAdapterDemo {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi", "Anh");

        Iterator<String> sourceIterator = names.iterator();
        Spliterator<String> source =
                Spliterators.spliteratorUnknownSize(
                        sourceIterator, Spliterator.ORDERED);

        String selected = StreamSupport.stream(source, false)
                .filter(s -> s.length() >= 4)
                .collect(Collectors.joining(", "));
        System.out.println("selected = " + selected);

        Iterator<String> backToIterator =
                Spliterators.iterator(List.of("X", "Y").spliterator());
        StringJoiner joined = new StringJoiner(", ");
        while (backToIterator.hasNext()) {
            joined.add(backToIterator.next());
        }
        System.out.println("back = " + joined);
    }
}
```

```bash
javac SpliteratorAdapterDemo.java
java SpliteratorAdapterDemo
```

```text
selected = Binh
back = X, Y
```

This adapter does not turn an inherently **sequentially read** iterator into a source capable of arbitrary cost-free splitting. `spliteratorUnknownSize` may batch elements to allow a limited degree of splitting, but effectiveness depends on the source's nature, size, and the cost of fetching each element.

In particular, after handing `sourceIterator` to `spliteratorUnknownSize(...)`, **do not continue calling `next()` on the original iterator** while the Spliterator is active. The adapter API specifies undefined behavior if both the original iterator and its wrapping Spliterator are used. Similarly, `Spliterators.iterator(spliterator)` merely creates another way to drive the Spliterator without copying the source data.

If the exact size is known upfront and the source has appropriate semantics, `Spliterators.spliterator(iterator, size, characteristics)` is another overload. Do not manually set `SIZED`/`SUBSIZED` on a source that can arbitrarily add or remove elements.

## 10. Primitive specialization: avoiding boxing with primitive numbers

`Spliterator` has primitive-specific specializations:

- `Spliterator.OfInt` paired with `IntConsumer`.
- `Spliterator.OfLong` paired with `LongConsumer`.
- `Spliterator.OfDouble` paired with `DoubleConsumer`.

Correspondingly, `PrimitiveIterator.OfInt` has `nextInt()`, `PrimitiveIterator.OfLong` has `nextLong()`, and `PrimitiveIterator.OfDouble` has `nextDouble()`. These APIs remain active in modern Java.

Save `PrimitiveSpliteratorDemo.java`:

```java
import java.util.PrimitiveIterator;
import java.util.Spliterator;
import java.util.stream.IntStream;
import java.util.stream.StreamSupport;

public class PrimitiveSpliteratorDemo {
    public static void main(String[] args) {
        Spliterator.OfInt numbers =
                IntStream.rangeClosed(1, 4).spliterator();

        int[] total = {0};
        while (numbers.tryAdvance(
                (int value) -> total[0] += value)) {
            // The addition action is inside the IntConsumer above.
        }
        System.out.println("manualSum = " + total[0]);

        int streamSum = StreamSupport.intStream(
                IntStream.rangeClosed(1, 4).spliterator(), true)
                .sum();
        System.out.println("streamSum = " + streamSum);

        PrimitiveIterator.OfInt it =
                IntStream.of(7, 8).iterator();
        System.out.println("iterator = " +
                it.nextInt() + ", " + it.nextInt());
    }
}
```

```bash
javac PrimitiveSpliteratorDemo.java
java PrimitiveSpliteratorDemo
```

```text
manualSum = 10
streamSum = 10
iterator = 7, 8
```

The lambda with parameter `int value` selects the overload taking `IntConsumer`, avoiding converting `int` to `Integer` just to invoke the action. Likewise, `StreamSupport.intStream(...)` creates an `IntStream` with built-in reductions such as `sum`, `average`, and `summaryStatistics`.

`total[0]` in the **sequential** traversal snippet is only to illustrate receiving a primitive value through an action; do not use the same `total` array as a shared mutable accumulator across multiple threads. In regular programs, `IntStream.sum()` is safer and expresses intent more clearly. You also do not need to build a custom Spliterator just to sum an array of numbers.

## 11. `Iterator.remove()`: a meaningful difference

`Iterator` supports `remove()` as an **optional** operation that can remove the element just returned by `next()` if the source and iterator support it. `Spliterator` has no equivalent method: it focuses on traversing for processing and splitting sources, not controlling collection mutation.

Example where removal is permitted while traversing an `ArrayList` via Iterator. Save `IteratorRemoveDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorRemoveDemo {
    public static void main(String[] args) {
        List<String> labels =
                new ArrayList<>(List.of("keep", "remove", "keep2"));

        Iterator<String> it = labels.iterator();
        while (it.hasNext()) {
            if ("remove".equals(it.next())) {
                it.remove();
            }
        }
        System.out.println(labels);
    }
}
```

```bash
javac IteratorRemoveDemo.java
java IteratorRemoveDemo
```

```text
[keep, keep2]
```

Here the source is a mutable `ArrayList`. `List.of(...)` creates an unmodifiable list, which was **copied** into the `ArrayList`. Calling `remove()` on the iterator of `List.of(...)` itself is unsupported.

When you want to filter/remove multiple elements by condition, you can use `labels.removeIf("remove"::equals)` on a mutable collection that supports modification, or keep the original data and create a new list via `stream().filter(...).toList()` (Java 16+). Do not mutate the source collection directly inside a Spliterator's `forEachRemaining` or a Stream and expect `ConcurrentModificationException` to always catch the bug.

## 12. Relationship with parallel streams and encounter order

`Spliterator` is an important factor enabling parallel Stream computation: the runtime can call `trySplit()` to divide data into multiple tasks. How effective this is also depends on whether the source can be split quickly/evenly, the per-element processing cost, the cost of merging results, and task management. If the source cannot split efficiently, `parallelStream()` may not be faster.

Several principles:

1. **`ORDERED` does not force `Stream.forEach` to run in order.** For a parallel Stream, `forEach` is a terminal operation that **does not guarantee action order**. Use `forEachOrdered` if encounter order is truly required.
2. **`trySplit` does not make actions concurrent.** Only the algorithm using the Spliterator decides which partition goes to which thread.
3. **Each Spliterator may only be driven by one thread at a time.** One thread may split and hand a child Spliterator to another thread; do not concurrently call `tryAdvance` on the same object.
4. **Do not assume a fixed number of splits** or task completion order. Reduction results must obey associativity/identity/collector contracts.
5. **Sources may be unordered:** Spliterators of some `Set`s or concurrent structures have no encounter order; `forEachOrdered` cannot invent a key-based order when the source provides none.

Example demonstrating ordered results with an ordered source; save `SpliteratorOrderDemo.java`:

```java
import java.util.List;
import java.util.stream.StreamSupport;

public class SpliteratorOrderDemo {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4, 5);

        StreamSupport.stream(numbers.spliterator(), true)
                .forEachOrdered(System.out::print);
        System.out.println();

        int sum = StreamSupport.stream(
                numbers.spliterator(), true)
                .mapToInt(Integer::intValue)
                .sum();
        System.out.println("sum = " + sum);
    }
}
```

```bash
javac SpliteratorOrderDemo.java
java SpliteratorOrderDemo
```

```text
12345
sum = 15
```

`forEachOrdered` preserves the encounter order of `List` even when the pipeline has the parallel flag, though it may give up some parallel benefit due to maintaining action order. Replacing it with `forEach` may print the digits in arbitrary order; therefore do not use stdout from `parallel().forEach(...)` as proof that a program is ordered.

## 13. Source modification, fail-fast, and late binding

A very important point when holding an `Iterator`/`Spliterator` directly: **not every source tolerates structural modification during traversal**.

- Iterators and Spliterators of many mutable collections like `ArrayList` often use a best-effort **fail-fast** mechanism that may throw `ConcurrentModificationException` upon detecting invalid modification. Fail-fast is a **bug-detection aid**, not a data-safety mechanism or proof of thread safety.
- Some Spliterators are **late-binding**: they only bind to the source upon starting traversal, starting a split, or the first query of estimated size. For example, `ArrayList.spliterator()` has late-binding and fail-fast policies. Do not rely on this detail to arbitrarily mutate the source after creating a Spliterator.
- A source reporting `IMMUTABLE` cannot be structurally modified during traversal; a source reporting `CONCURRENT` permits concurrent modification according to the collection's **specific policy**. These two characteristics mean different things; do not mark a top-level Spliterator with both `IMMUTABLE|CONCURRENT`.
- While a Stream is processing, `filter`/`map`/`forEach` functions should be **non-interfering** on sources not designed for concurrent modification. If modification is needed, perform it before or after traversal, or use an API supporting the proper modification contract.
- If an action throws an exception during `tryAdvance`/`forEachRemaining`, do not assume the remaining state can continue to be consumed as before.

A good practice is to create a data **snapshot** if business logic requires a stable set of elements while others may update it, or use a concurrent structure with clearly designed semantics if updates actually need to be observed. Simply placing `synchronized` around print/log output does not make an arbitrary mutable source safe for multiple threads to modify while a Spliterator is traversing it.

## 14. When do you need to write a custom Spliterator?

Most applications only need `List.stream()`, `Arrays.stream(...)`, `Files.lines(...)`, or built-in Stream APIs. A **custom Spliterator** is a low-level tool suitable when building a custom library/data structure and wanting to:

- Traverse a tree, array slice, data page, or data generator in a controlled manner.
- Split into **non-overlapping** regions so parallel processing can operate on them.
- Accurately declare `ORDERED`/`SIZED`/`SORTED`/other flags for the source.
- Defer source access or use a supplier at the moment the terminal operation starts.
- Reduce boxing via `OfInt`/`OfLong`/`OfDouble` when elements are primitives.

Important implementation constraints:

1. `tryAdvance(action)` must apply the action to **at most one remaining element** and return the proper boolean; do not return `true` when no element was actually consumed.
2. `forEachRemaining(action)` must properly process the remainder and respect `ORDERED` if declared. In many cases you can rely on the default implementation calling `tryAdvance` repeatedly.
3. `trySplit()` must return a Spliterator managing a portion that **no longer belongs** to the original Spliterator after splitting; if the source is ordered, the returned child is a prefix.
4. Characteristic flags must be consistent with the data: do not set `SIZED` when exact size is unknown, `DISTINCT` when duplicates may exist, or `SORTED` if order is not guaranteed.
5. If exact sizes are needed for sub-parts, only declare `SUBSIZED` when every sub-part truly satisfies it.
6. Clearly document the source binding policy and detect structural interference if the source is neither `IMMUTABLE` nor `CONCURRENT`.
7. After splitting, child Spliterators must have clear ownership, without sharing mutable cursors that cause the same element to be emitted twice.
8. With Streams, prefer contract-compliant reduction/collect and avoid side effects that mutate the source.

Java also provides `Spliterators.AbstractSpliterator<T>` and abstract primitive variants to assist implementation; they can provide a batch-based `trySplit` mechanism and are useful for sources hard to split evenly. However, implementing `Spliterator` must follow the source's real characteristics rather than merely “adding the interface to run fast in parallel”.

### `StreamSupport.stream(supplier, characteristics, parallel)`

A useful overload when a source is susceptible to modification prior to traversal:

```java
Stream<T> stream(
    Supplier<? extends Spliterator<T>> supplier,
    int characteristics,
    boolean parallel);
```

This is an illustrative API signature. The supplier is invoked after the terminal operation begins (at most once), reducing the window during which the source might be interfered with between pipeline creation and start of consumption. The passed `characteristics` **must match** the Spliterator supplied; otherwise, behavior is undefined. Do not use this overload just to make a stream “safe against arbitrary concurrent updates”.

## 15. Common mistakes when choosing `Iterator`/`Spliterator`

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `next()` when `hasNext() == false` | `NoSuchElementException` | Check beforehand or traverse with `forEachRemaining` |
| Forgetting `tryAdvance` consumed one element | Subsequent `forEachRemaining` starts **from the remainder** | Track elements already read |
| Calling `trySplit` then traversing only the original Spliterator | Skips elements moved to the child Spliterator | Process both the child and original portions |
| Assuming `trySplit` always splits in half | Wrong scheduling/assertions when source cannot split | Handle `null` and unbalanced splits |
| Setting `SIZED` or `SORTED` inaccurately | Stream may optimize based on false information | Declare only contract-compliant flags |
| Calling `getComparator()` without `SORTED` | `IllegalStateException` | Check characteristics first |
| Having two threads call `tryAdvance` on the same Spliterator | Undefined behavior | Assign ownership of separate Spliterators |
| Calling `Iterator.remove()` on an unsupported source | `UnsupportedOperationException` | Use a supporting mutable collection or produce a filtered result |
| Modifying source `ArrayList` while traversing | Potential error or invalid results | Do not interfere with source during traversal |
| Reusing a Spliterator already consumed by a Stream | No longer in initial traversal state | Create a new Spliterator |
| Expecting `parallel` to always be faster | Can be slower due to overhead, poor splitting | Measure with real workloads |
| Believing `CONCURRENT` means the Spliterator itself is thread-safe | Race condition from multiple callers acting together | Distinguish concurrent source from driving the traversal object |

## 16. Self-check exercises

**Exercise 1 — Corresponding APIs.** Given a `List<String>`, traverse using both `Iterator` and `Spliterator` and explain which elements remain after each `next`/`tryAdvance` call.

**Exercise 2 — Splitting data.** Given a `List<Integer>` with six elements, obtain a Spliterator and call `trySplit` once. How do you ensure no elements are missed even if `trySplit` returns `null` or returns a part of arbitrary size?

**Exercise 3 — Converting to a Stream.** From an Iterator with encounter order, create a Spliterator and collect a list of strings at least 6 characters long; do not reuse the original Iterator after wrapping.

**Exercise 4 — Concurrency reasoning.** If a Spliterator's source has `CONCURRENT`, can multiple threads concurrently call `tryAdvance` on the same Spliterator? Explain from the ownership contract.

Reference solution for exercises 2–3, saved as `SpliteratorPractice.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

public class SpliteratorPractice {
    public static void main(String[] args) {
        List<String> names =
                List.of("Java", "Stream", "API", "Spliterator");

        Spliterator<String> rest = names.spliterator();
        Spliterator<String> first = rest.trySplit();

        List<String> recovered = new ArrayList<>();
        if (first != null) {
            first.forEachRemaining(recovered::add);
        }
        rest.forEachRemaining(recovered::add);
        System.out.println("recovered = " + recovered);
        System.out.println("equal = " + recovered.equals(names));

        Iterator<String> it = names.iterator();
        Spliterator<String> source =
                Spliterators.spliteratorUnknownSize(
                        it, Spliterator.ORDERED);
        List<String> longNames = StreamSupport.stream(source, false)
                .filter(name -> name.length() >= 6)
                .collect(Collectors.toList());
        System.out.println("longNames = " + longNames);
    }
}
```

```bash
javac SpliteratorPractice.java
java SpliteratorPractice
```

```text
recovered = [Java, Stream, API, Spliterator]
equal = true
longNames = [Stream, Spliterator]
```

Exercise 1: `Iterator.next()` retrieves the next element, while `Spliterator.tryAdvance(action)` passes the next element to the action. Though the delivery mechanism differs, both advance the traversal position and do not automatically rewind. Exercise 4: **No**; `CONCURRENT` describes a data source that can be concurrently modified, whereas a single Spliterator instance is not an interface for multiple threads to drive one cursor simultaneously.

## 17. Checklist before applying

- Do I only need to traverse element by element? Is `Iterator` or a `for-each` loop simpler?
- Do I need to feed a custom source into a Stream or support work splitting? Are `Spliterator`/`StreamSupport` appropriate?
- If calling `trySplit`, have I processed both the child object and the remainder of the original object?
- Is encounter order genuinely preserved, or am I assuming order from an unordered source?
- Do the `ORDERED`/`SIZED`/`SUBSIZED`/`CONCURRENT` flags I use match their contracts?
- Am I accidentally operating concurrently on **the same Spliterator** or continuing to use an original Iterator wrapped by an adapter?
- Does the mutable source have a clear modification-during-traversal policy? Have I avoided side effects that interfere with the source?
- If elements are primitives, should I use `Spliterator.OfInt`/`OfLong`/`OfDouble`?
- Is writing a custom Spliterator really necessary compared to built-in Stream/Collection APIs?

## 18. Current Java documentation

- Oracle Java SE 26 — `Spliterator<T>`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html
- Oracle Java SE 26 — `Iterator<E>`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Iterator.html
- Oracle Java SE 26 — `Spliterators`, adapters between Iterator/Spliterator: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterators.html
- Oracle Java SE 26 — `StreamSupport`, creating a Stream from a Spliterator: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/StreamSupport.html
- Oracle Java SE 26 — `java.util.stream`, ordering/non-interference/parallelism: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html

**Conclusion:** `Iterator` provides a ask-and-pull protocol for a single traversal path; `Spliterator` adds an action-receiving protocol, splitting of untraversed data, and reporting of source characteristics. Understanding `trySplit`, encounter order, and ownership helps you use parallel Streams correctly without manually managing every thread.
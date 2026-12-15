# Spliterator: estimateSize() and getExactSizeIfKnown() in Java

> **Scope:** Java 8 — Spliterator topic. This lesson explains the two methods for estimating and determining the number of remaining elements, along with the `SIZED`/`SUBSIZED` contracts, source splitting, and considerations when processing parallel Streams. These APIs date from Java 8 and remain applicable in current Java.

## 1. The problem to solve

When a Java Stream processes a dataset, especially via a parallel stream, the framework needs to decide how many parts to split the source into, whether enough work remains to split further, and to what extent result capacity can be preallocated. The `java.util.Spliterator<T>` interface provides two size-related answers:

- `estimateSize()`: **estimates** the number of *remaining* elements the Spliterator will yield if traversed to completion. The result is not automatically exact.
- `getExactSizeIfKnown()`: retrieves the **exact size if the Spliterator reports the `SIZED` characteristic**, otherwise returns `-1L`.

These methods provide **information about the source before/during traversal**. They are not equivalent to collecting all elements and counting them.

Simple example on a fixed array:

~~~java
int[] values = {10, 20, 30, 40, 50, 60};
Spliterator.OfInt spliterator = Arrays.spliterator(values);

System.out.println(spliterator.estimateSize());         // 6
System.out.println(spliterator.getExactSizeIfKnown());  // 6
~~~

This is an **illustrative snippet**, requiring `import java.util.Arrays;` and `import java.util.Spliterator;`. A Spliterator created from an array has `SIZED` and `SUBSIZED`, so before traversal, its exact size is `6`.

Conversely, a Spliterator created from an Iterator of unknown size may actually contain **six real elements**, yet still return `-1` when queried for exact size. “Unknown” does not mean “empty”.

## 2. API contract: reading each value accurately

### 2.1. estimateSize()

Signature:

~~~java
long estimateSize();
~~~

Meaning per Javadoc: returns an **estimate of the number of elements that would be encountered by a complete `forEachRemaining` traversal**. If the element count is infinite, unknown, or too expensive to compute, the method is permitted to return `Long.MAX_VALUE`.

| Observed value | Correct interpretation |
| --- | --- |
| `0L` | Estimated zero elements remaining; if `SIZED` under guaranteed conditions, then genuinely empty. |
| `6L` | Estimated six elements remaining; only a guaranteed exact count if appropriate `SIZED` guarantees apply. |
| `100L` | Estimated around one hundred elements; for non-`SIZED` sources, may deviate significantly. |
| `Long.MAX_VALUE` | **Sentinel value** when infinite, unknown, or too costly to compute; must not be treated as the actual element count. |

**Two wrong inferences to avoid:**

1. Having `estimateSize() == 10` **does not prove** the source has exactly ten elements.
2. Having `estimateSize() == Long.MAX_VALUE` **does not prove** the source is infinite; a finite source lacking size metadata can also return this value.

The word “remaining” is crucial: it is not the `Collection.size()` of the entire original source if the Spliterator has already traversed or split elements into another Spliterator.

### 2.2. getExactSizeIfKnown()

Signature:

~~~java
default long getExactSizeIfKnown();
~~~

The default implementation's contract is equivalent to:

~~~java
return hasCharacteristics(Spliterator.SIZED)
        ? estimateSize()
        : -1L;
~~~

This is an **expression describing the default implementation**, not full code of a standalone method. It simply checks the `SIZED` flag and returns `estimateSize()` or `-1L`; it **does not** traverse the source to count and performs no extra data analysis.

| Situation | `getExactSizeIfKnown()` |
| --- | --- |
| Spliterator reports `SIZED`, has 6 untraversed elements, and estimate per contract is 6 | `6L` |
| Spliterator reports `SIZED`, source is empty | `0L` |
| Spliterator **does not** report `SIZED`, even though 6 elements actually exist | `-1L` |
| Spliterator **does not** report `SIZED`, even though `estimateSize()` happens to equal 6 | **Still `-1L`** |
| Does not report `SIZED`, `estimateSize()` is `Long.MAX_VALUE` | `-1L` |

**`-1L` means “no exact count committed”, not “there are -1 elements” or “there are no elements”.** Before casting to `int` or allocating an array from this result, check the condition explicitly.

### 2.3. What do these two methods NOT do?

- They do not **turn** a Spliterator into `SIZED` if it did not already declare the flag.
- They are not required to **traverse all** data to compute size.
- They do not substitute for `Stream.count()`, `Collection.size()`, or `List.size()`.
- They do not automatically detect whether another thread modified the source data between calls.
- They do not promise thread counts, task counts, or parallel execution speed.

A source can be finite, lack `SIZED`, and still yield all elements normally; do not skip data merely because `getExactSizeIfKnown() == -1`.

## 3. SIZED and SUBSIZED: when is the estimate truly exact?

Both characteristics belong to `java.util.Spliterator`, not `Collector.Characteristics`.

### 3.1. SIZED

`Spliterator.SIZED` means that `estimateSize()` **prior to traversal or splitting** represents an **exact finite size** of the elements that will be encountered in a full traversal, **assuming no structural modification of the source violating the contract**.

Example: a fresh Spliterator from a fixed `int[]` array has sufficient metadata to know how many elements remain to be traversed.

**Important caveat in the Javadoc:** If a Spliterator only has `SIZED` and has already been partially traversed or split, the general guarantee of exactness at all later points may no longer hold as at the start. Calling `getExactSizeIfKnown()` which delegates to `estimateSize()` **does not add new guarantees on its own**. Never write custom algorithms assuming size is always updated exactly after every action unless the implementation promises it.

Some real implementations (such as array Spliterators) do update remaining counts accurately; however, general code should rely on the `Spliterator` contract or the stricter contract of the specific source.

### 3.2. SUBSIZED

`Spliterator.SUBSIZED` is a **stronger contract when splitting a source**: every child Spliterator produced by `trySplit()` also has the **`SIZED` and `SUBSIZED`** characteristics.

A Spliterator with `SUBSIZED` must also have `SIZED`; otherwise, its characteristic set is inconsistent. Unlike plain `SIZED`, `SUBSIZED` allows reasoning about partition sizes after splitting.

| Question | `SIZED` | `SUBSIZED` |
| --- | --- | --- |
| Is the size of a fresh Spliterator, before traversal/splitting, exact? | Yes, under contract conditions | Yes, since it must also be `SIZED` |
| Are child Spliterators guaranteed to report `SIZED` too? | **No** | **Yes** |
| Do all child Spliterators also have `SUBSIZED`? | **No** | **Yes** |
| After a successful `trySplit()`, do the two parts' sizes sum to the prior size? | Only general inequality constraint | **Yes**, per contract |
| Required to split 50/50? | No | **No** |

`SUBSIZED` **does not** mean a Spliterator can always split at any moment. `trySplit()` is still allowed to return `null` due to an empty source, unsplittability, unreasonable cost, or traversal state.

### 3.3. Why is SIZED without SUBSIZED still useful?

Imagine a tree that maintains an exact total element counter, without maintaining separate counters for every subtree. The root Spliterator can know the exact size of the whole tree (**`SIZED`**) while the exact size of each post-split part is unknown (**not `SUBSIZED`**). This model is cited in the Javadoc to distinguish the two flags; not every tree structure in the JDK behaves this way.

For parallel streams, `SIZED` can assist work planning, while `SUBSIZED` is particularly useful for pre-sizing each branch accurately. However, having an exact size **does not guarantee** parallel execution will run or automatically be faster.

## 4. How does trySplit() affect estimateSize()?

### 4.1. Before and after splitting

`trySplit()` has signature:

~~~java
Spliterator<T> trySplit();
~~~

When splitting succeeds, the method returns a new Spliterator covering **some elements that the original Spliterator will no longer traverse**. For an `ORDERED` Spliterator, the new part must be a **strict prefix** of the untraversed elements in encounter order.

Suppose before splitting:

~~~text
Source with 8 elements:
[1, 2, 3, 4, 5, 6, 7, 8]
    estimateSize() = 8, getExactSizeIfKnown() = 8
~~~

One **possible** split:

~~~text
                  [1,2,3,4,5,6,7,8]
                     trySplit()
                     /        \
          prefix [1,2,3,4]    remaining [5,6,7,8]
             size = 4              size = 4
~~~

This is only an **illustrative model**; Java does not promise splitting into two equal halves. With `SUBSIZED`, if splitting succeeds, estimated counts are guaranteed:

~~~text
estimateSize(before split)
    = estimateSize(prefix after split)
      + estimateSize(remaining after split)
~~~

For instance, the sum remains `8` even if the framework splits into `3 + 5` or `1 + 7` (if such a split suits the implementation).

For a general Spliterator **without `SUBSIZED`**, the specification only constrains the inequality:

~~~text
estimateSize(before split)
    >= estimateSize(prefix after split)
       + estimateSize(remaining after split)
~~~

Do not assume equality; and with unknown values like `Long.MAX_VALUE`, **never blindly add `long` values** because overflow can occur.

### 4.2. Do not assume a fixed number of splits

A program should not rely on assumptions such as:

- `trySplit()` always returns a new object when more than one element remains.
- The two halves are always equal in size.
- `estimateSize()` is guaranteed to halve after every `trySplit()` call.
- Simply being splittable makes parallel execution fast.
- `getExactSizeIfKnown()` on every child Spliterator is non-`-1` even if the parent only has `SIZED`.

For finite sources, repeated `trySplit()` calls must **eventually reach a point where further splitting stops**. However, the number of splits and partition sizes depend on data structure, source characteristics, and implementation.

### 4.3. Does splitting imply thread safety?

Spliterators are **not thread-safe by default**. Typically one thread splits a Spliterator and hands the *other* Spliterator to a separate task, avoiding two threads concurrently calling `tryAdvance`/`trySplit` on **the exact same object**. The two size methods do not make traversal thread-safe.

The `Spliterator.CONCURRENT` flag (the source has a consistency policy under concurrent modification) is also **different** from `Collector.Characteristics.CONCURRENT` (an accumulator can receive concurrent updates on the same container). Do not mix up the two concepts.

## 5. Runnable example: SIZED, SUBSIZED, unknown-size source, and splitting

Save the following program as **SpliteratorSizeDemo.java**. The example intentionally **does not print exact per-part sizes after splitting**, because the contract does not mandate a fixed splitting strategy. Instead, it prints only guaranteed outcomes.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

public class SpliteratorSizeDemo {
    public static void main(String[] args) {
        int[] values = {10, 20, 30, 40, 50, 60};

        // Spliterator.OfInt from array: known size and splittable.
        Spliterator.OfInt sized = Arrays.spliterator(values);
        System.out.println("sized flag = "
                + sized.hasCharacteristics(Spliterator.SIZED));
        System.out.println("subsized flag = "
                + sized.hasCharacteristics(Spliterator.SUBSIZED));
        System.out.println("estimate initially = " + sized.estimateSize());
        System.out.println("exact initially = "
                + sized.getExactSizeIfKnown());

        // Do not assume trySplit always produces two equal halves.
        long beforeSplit = sized.estimateSize();
        Spliterator.OfInt prefix = sized.trySplit();
        long remainingEstimate = sized.estimateSize();
        long prefixEstimate =
                prefix == null ? 0L : prefix.estimateSize();
        System.out.println("split sizes add up = "
                + (beforeSplit == remainingEstimate + prefixEstimate));

        // With ORDERED, the returned portion is a prefix.
        List<Integer> rejoined = new ArrayList<>();
        if (prefix != null) {
            prefix.forEachRemaining((int n) -> rejoined.add(n));
        }
        sized.forEachRemaining((int n) -> rejoined.add(n));
        System.out.println("rejoined = " + rejoined);

        // Finite iterator, but factory intentionally has no initial size knowledge.
        Spliterator<Integer> unknown =
                Spliterators.spliteratorUnknownSize(
                        Arrays.asList(10, 20, 30, 40, 50, 60)
                                .iterator(),
                        Spliterator.ORDERED);
        System.out.println("unknown sized flag = "
                + unknown.hasCharacteristics(Spliterator.SIZED));
        System.out.println("unknown exact = "
                + unknown.getExactSizeIfKnown());

        // Count elements actually using a stream terminal operation.
        long actualCount = StreamSupport.stream(unknown, false).count();
        System.out.println("unknown actual count = " + actualCount);

        // Empty source with SIZED: exact size is 0.
        Spliterator.OfInt empty = Arrays.spliterator(new int[0]);
        System.out.println("empty exact = "
                + empty.getExactSizeIfKnown());

        // Fresh Spliterator from array, used in a parallel pipeline.
        List<Integer> doubled =
                StreamSupport.intStream(Arrays.spliterator(values), true)
                        .map(n -> n * 2)
                        .boxed()
                        .collect(Collectors.toList());
        System.out.println("parallel doubled = " + doubled);
    }
}
~~~

Compile with JDK 17+ targeting Java 8 language and API:

~~~bash
javac --release 8 SpliteratorSizeDemo.java
java SpliteratorSizeDemo
~~~

**Expected stdout:**

~~~text
sized flag = true
subsized flag = true
estimate initially = 6
exact initially = 6
split sizes add up = true
rejoined = [10, 20, 30, 40, 50, 60]
unknown sized flag = false
unknown exact = -1
unknown actual count = 6
empty exact = 0
parallel doubled = [20, 40, 60, 80, 100, 120]
~~~

**Output analysis:**

1. `Arrays.spliterator(int[])` creates an array Spliterator with `SIZED` and `SUBSIZED`, so the initial size is `6` and both size methods return `6`.
2. When `trySplit()` succeeds, `SUBSIZED` guarantees the two parts' sizes sum to the prior size. Even if the Spliterator did not split on that call, `prefix` would be `null` and `sized` would retain everything; the check still holds.
3. Arrays have an encounter order. The newly split part (if any) is a prefix, so traversing the prefix then the remainder reconstructs `[10, 20, 30, 40, 50, 60]`.
4. `Spliterators.spliteratorUnknownSize(iterator, ORDERED)` **does not report `SIZED` or `SUBSIZED`**. The real data still has six elements, but `getExactSizeIfKnown()` returns `-1`.
5. `StreamSupport.stream(unknown, false).count()` is a terminal operation on the unconsumed Spliterator and returns **the actual count of `6`**. Do not try to reuse `unknown` to count again.
6. A fresh Spliterator from an empty array is known to have exactly `0` elements, completely distinct from `-1`.
7. `StreamSupport.intStream(..., true)` creates a parallel `IntStream` from a fresh Spliterator. Regardless of how the scheduler splits the source, a pure `map` and a `List` collector on an ordered stream still yield values in encounter order.

All printed lines are **independent of thread count, execution timing, or post-split branch sizes**.

## 6. Why can a Spliterator of unknown size still process a Stream?

A source not reporting `SIZED` simply states **there is no commitment on the remaining count**. It **does not** prevent:

- Calling `tryAdvance` or `forEachRemaining` to retrieve data.
- Calling `trySplit` if the implementation supports it; splitting capability may be limited.
- Creating a Stream via `StreamSupport.stream(spliterator, false/true)`.
- Using terminal operations such as `count`, `collect`, `reduce`, or `forEach` per their contracts.

For example, an Iterator reading sequentially from a streamed input might not know the line count upfront. A Spliterator wrapping that Iterator can still traverse the data until exhausted.

### 6.1. Estimated count is not a hard limit

If `estimateSize()` on a non-`SIZED` Spliterator returns `100`, that does not mean the 101st `tryAdvance` call is forbidden. The estimate only serves planning; actual element count is determined by traversal and source state.

Similarly, if `Long.MAX_VALUE` is returned because the count is unknown upfront, never allocate an array of that capacity; it is a **sentinel**, not an allocation directive.

### 6.2. getExactSizeIfKnown does not “go count for you”

The code below is **wrong in intent** if business logic genuinely needs to know the element count:

~~~java
long total = unknown.getExactSizeIfKnown();
// For unknown without SIZED, total == -1.
// Cannot treat -1 as total record count or a data error.
~~~

This is an illustrative snippet; `unknown` is an untraversed Spliterator created from a source not reporting `SIZED`.

If you must know the true count of a finite source, you need to **traverse the data** to count it or use a source providing exact metadata:

~~~java
long total = StreamSupport.stream(unknown, false).count();
~~~

This count **consumes the Spliterator**. For very large or infinite sources, counting can take significant time, resources, or fail to finish. Do not call `count()` casually just to pre-size a buffer if you do not actually need the count result.

### 6.3. Infinite sources

A source may generate data infinitely, such as `Stream.iterate(0, n -> n + 1)` in Java 8. There is no finite element count to report. Never invoke terminal `count()` on an unbounded infinite source; the computation will not finish under normal conditions.

To work with a finite number of elements, bound the pipeline according to business logic, e.g.:

~~~java
long firstHundred = Stream.iterate(0, n -> n + 1)
        .limit(100)
        .count();
// 100
~~~

This is an illustrative snippet requiring `import java.util.stream.Stream;`. `limit(100)` gives the **pipeline output** a finite 100 elements; that **does not** mean the original source Spliterator turns into `SIZED` or that an exact total can be derived from the infinite source.

## 7. Differences between Collection.size(), Stream.count(), and the two Spliterator methods

| API | Kind of question answered | Consumes pipeline? | Key caveat |
| --- | --- | --- | --- |
| `Collection.size()` | Current element count of the collection at call time, per collection contract | Does not create/consume a Stream | Collection metadata; does not describe filtered Stream subsets |
| `Spliterator.estimateSize()` | Estimate of **remaining elements of the Spliterator** | Does not require full traversal to count | Not guaranteed exact; `Long.MAX_VALUE` may be a sentinel |
| `Spliterator.getExactSizeIfKnown()` | Size per `SIZED` if present, otherwise `-1` | Does not require full traversal to count | Only checks characteristic; does not turn unknown size into known |
| `Stream.count()` | Total elements of the **pipeline result** when terminal operation finishes | **Yes**, is a terminal operation | Implementation may use metadata to optimize, skipping callbacks that do not affect the result |

Example:

~~~java
List<Integer> data = Arrays.asList(1, 2, 3, 4, 5, 6);

int sourceSize = data.size();                     // 6
long evenCount = data.stream()
        .filter(n -> n % 2 == 0)
        .count();                                 // 3
~~~

This is an illustrative snippet; `data.size()` counts the **original collection**, whereas `Stream.count()` counts **elements after filtering**. The source Spliterator's `estimateSize()` cannot be used directly to infer how many elements remain after an arbitrary predicate.

### 7.1. Pipelines can change whether size is known upfront

Some operations preserve element count (like `map` with a function returning one value per input); others alter the count (like `filter`, `flatMap`, `distinct`).

- `map` does not change element count semantically, though you should check which characteristics the pipeline's actual Spliterator reports.
- `filter` can discard any number of elements; knowing the **pre-filter source** size is not enough to know the output size.
- `flatMap` can produce 0, 1, or many elements per input.
- `distinct` can remove duplicates, and the reduction depends on the data.
- `limit`/`skip` cap or skip elements along the pipeline; do not infer every intermediate Spliterator is `SIZED` merely because an element cap was applied.

When you need to query the size of a specific Spliterator, inspect characteristics **on that Spliterator itself**, without assuming every pipeline operation preserves all flags of the original Spliterator.

### 7.2. Do not build required logic on side effects of count()

Some pipelines have sufficient exact size information for `count()` to return the answer without traversing and invoking `peek`/`map` operations that cannot affect the count. Therefore:

~~~java
// Do not design required business logic relying on println inside peek:
long total = data.stream()
        .peek(System.out::println)
        .count();
~~~

This is an illustrative snippet. `total` must be correct per contract, but never use print counts to infer how `count` was computed or when stages executed.

## 8. Conditions limiting the reliability of estimateSize()

### 8.1. Partially traversed or partially split

`estimateSize()` describes the remainder, but the accuracy contract is conditional:

- With `SIZED` and before traversal/splitting: initial finite size is exact when no structural interference occurs.
- With `SUBSIZED` and before partial traversal: size info retains the necessary guarantees after splitting.
- With only `SIZED` after splitting or traversal: read the specific implementation's detailed contract; do not assume it is always exact.
- Without `SIZED`: only an estimate; it may happen to be right, but must not be relied upon.

Therefore, **do not rely on calling `getExactSizeIfKnown()` repeatedly after various actions without considering state and characteristics**.

### 8.2. Modified source

If a thread structurally modifies an `ArrayList` while a Spliterator is traversing it without appropriate support, the code may fail or yield undefined results. `estimateSize()` is not a snapshot lock, and `SIZED` does not make the source immutable.

For concurrent sources with their own consistency policies, size may change over time. The Javadoc notes that a **top-level** Spliterator should not report both `CONCURRENT` and `SIZED` because a finite size may change during traversal.

When point-in-time accuracy is required, choose a snapshot/synchronization or a data design with a clear consistency contract. Never use size metadata as a synchronization mechanism.

### 8.3. User-implemented Spliterators

If writing your own Spliterator, the implementer must:

1. Return an `estimateSize()` value matching the remaining element count, or `Long.MAX_VALUE` when unknown/infinite/too expensive.
2. Only declare `SIZED` if it can uphold the exact finite size contract per Javadoc conditions.
3. Only declare `SUBSIZED` if **every child Spliterator** also retains `SIZED` and `SUBSIZED`, and splitting satisfies the sum-of-sizes equation.
4. Ensure `trySplit()` neither duplicates nor drops elements; if `ORDERED`, the returned portion must be a prefix.
5. Keep characteristics consistent per contract; never attach flags merely hoping to boost performance.
6. Never treat a Spliterator as safe for multiple threads to concurrently invoke `tryAdvance`/`trySplit` on a single instance.

Wrong sizes or `SIZED`/`SUBSIZED` flags can cause the framework to apply optimizations on false premises. The consequence can be wrong results or hard-to-reproduce bugs, especially with parallel streams.

## 9. Common mistakes and fixes

### Mistake 1 — Treating estimateSize as an absolute size

**Wrong:** “`estimateSize() == 500`, so there are always exactly 500 elements.”  
**Right:** Only treat it as exact when `SIZED` is present and contract conditions are met. On a non-`SIZED` Spliterator, 500 is still just a guess.

### Mistake 2 — Treating -1 as empty

**Wrong:** If `getExactSizeIfKnown() == -1`, skip processing because “there is no data”.  
**Right:** `-1` is the **size unknown** sentinel. You can still traverse normally to process data.

### Mistake 3 — Treating Long.MAX_VALUE as the true total element count

**Wrong:** Allocating an array of size `estimateSize()` even when it equals `Long.MAX_VALUE`.  
**Right:** Distinguish the sentinel from an exact count; use growable allocation or incremental processing when size is unknown.

### Mistake 4 — Thinking SIZED always implies SUBSIZED

**Wrong:** The parent reports `SIZED`, so every child from `trySplit` must have an exact size.  
**Right:** This is only promised when `SUBSIZED` is also present; `SIZED` alone is not enough.

### Mistake 5 — Thinking SUBSIZED requires halving

**Wrong:** If there are initially 10 elements, the child must have 5 and the parent 5.  
**Right:** `SUBSIZED` commits to the sum of sizes, not balance; `trySplit` is still allowed to return `null`.

### Mistake 6 — Querying source size to infer post-filter element count

**Wrong:** From `source.spliterator().getExactSizeIfKnown() == 100`, inferring `stream.filter(p).count() == 100`.  
**Right:** `filter` can discard any number of elements; you must evaluate the pipeline result.

### Mistake 7 — Reusing a Spliterator already consumed by a Stream

**Wrong:** Creating a Stream from a Spliterator, running a terminal operation, and then reusing that same Spliterator as if the source were untouched.  
**Right:** Each computation needs a fresh Spliterator/Stream from a valid source.

### Mistake 8 — Blindly casting getExactSizeIfKnown to int without checking

**Wrong:** `new Object[(int) exact]` when `exact == -1` or greater than `Integer.MAX_VALUE`.  
**Right:** Only use it as capacity when guaranteed non-negative, within type/memory limits, and contract-compliant; otherwise grow dynamically or choose another strategy.

### Mistake 9 — Assuming size metadata proves parallel execution will be fast

**Wrong:** A source with `SIZED`/`SUBSIZED` is guaranteed to speed up.  
**Right:** Size helps work splitting/preallocation, while actual speed depends on per-element processing cost, split strategy, result merging, overhead, and machine resources.

### Mistake 10 — Splitting or traversing the same Spliterator concurrently

**Wrong:** Two workers operating directly on the same Spliterator instance without guarantees.  
**Right:** Split and hand each separate instance to one task; never treat the two size methods as synchronization.

## 10. Proper usage in real-world scenarios

### 10.1. Only needing an estimate to decide whether to split further

A parallel algorithm can use `estimateSize()` to decide “is this chunk large enough to split?”. For non-`SIZED` sources, the value is only a heuristic. Do not use it to decide which elements may be skipped.

~~~java
// Illustrates the idea; not a complete fork/join algorithm.
if (spliterator.estimateSize() > threshold) {
    Spliterator<T> prefix = spliterator.trySplit();
    if (prefix != null) {
        // Can process prefix in one task and the remainder in another.
    }
}
~~~

Here `spliterator` is an untraversed Spliterator, `threshold` is a suitable cutoff, and `T` is an existing type parameter. This snippet only describes **the work-splitting idea**; it does not manage threads or combine results.

### 10.2. Needing to preallocate a storage structure

You can consult `getExactSizeIfKnown()` to preallocate capacity **when** exact size is known, within memory limits, and free from out-of-contract source mutation. If `-1` is returned, do not treat it as an exception or a valid size; proceed with a growable container or an algorithm that needs no preallocation.

Note: even with an exact size, **element count** is not **memory size in bytes**. Each object, entry, or collection has its own overhead; allocating everything upfront for a huge size can exhaust the heap.

### 10.3. Needing to count data after a transformation

If the goal is “how many items qualify after filtering?”, use `filter(...).count()` and let the Stream execute the terminal operation per contract. Do not deduce it from the source's `estimateSize()`.

### 10.4. Sources of unknown size

Use `Spliterators.spliteratorUnknownSize` when starting from an Iterator lacking reliable metadata. Do not fabricate `SIZED`/`SUBSIZED` just to supply a guessed number; this factory intentionally strips those two characteristics because size is not guaranteed.

## 11. Self-check exercises

**Question 1.** A Spliterator lacks `SIZED`, `estimateSize()` returns `12`, and there are actually 12 elements. What does `getExactSizeIfKnown()` return?

**Answer:** `-1L`. Even though the estimate happens to match, the default method still checks the `SIZED` characteristic.

**Question 2.** For a finite source whose element count is unknown, can `estimateSize()` return `Long.MAX_VALUE`? Does that prove the source is infinite?

**Answer:** It can return `Long.MAX_VALUE`; it does not prove the source is infinite, because this is also the sentinel for **unknown or too costly to compute**.

**Question 3.** For a fresh Spliterator from a six-element array, with `SIZED` and `SUBSIZED`, what does `getExactSizeIfKnown()` return?

**Answer:** `6L` before traversal/splitting. For an empty array, the result is `0L`, not `-1L`.

**Question 4.** After a successful `trySplit` on a `SUBSIZED` Spliterator, must the two parts' sizes be equal? What do the two sizes sum to?

**Answer:** They are not required to be equal. The sum of the two `estimateSize()` values after splitting must equal `estimateSize()` before splitting, per the `SUBSIZED` contract.

**Question 5.** A Spliterator reports `SIZED` but not `SUBSIZED`. Are all child Spliterators guaranteed to be `SIZED`?

**Answer:** No. `SIZED` only describes the current Spliterator under guaranteed conditions. To guarantee every child has `SIZED` and `SUBSIZED`, `SUBSIZED` is needed on the parent.

**Question 6.** If `getExactSizeIfKnown() == -1`, can you call `StreamSupport.stream(spliterator, false).count()` to count a finite source accurately?

**Answer:** Yes, if the source is finite and validly traversable. This is a terminal operation that consumes the Spliterator; the cost can be high, so count only when genuinely needed.

**Question 7.** Why can't you use the source size to conclude the element count after `filter`?

**Answer:** Because `filter` can drop elements. Pre-filter size is not enough to know how many elements satisfy the predicate.

**Question 8.** Does a `SUBSIZED` Spliterator guarantee `trySplit()` always succeeds on a large dataset?

**Answer:** No. `SUBSIZED` commits to the sizes of parts **if** splitting succeeds; it does not commit to splittability at all times.

**Question 9.** Is `getExactSizeIfKnown()` always safe to use as the array length in `new Object[(int) size]`?

**Answer:** No. The value may be `-1`, may exceed `int` range, or may exceed memory limits; use it only when all conditions are satisfied.

## 12. Takeaways

- `estimateSize()` **estimates the remaining element count**, and may return `Long.MAX_VALUE` for infinite, unknown, or too-expensive-to-compute sources.
- `getExactSizeIfKnown()` by default returns `estimateSize()` if `SIZED` is present, otherwise **`-1L`**. It does not traverse to count.
- `SIZED` guarantees an exact initial finite size under Javadoc conditions; it **does not automatically guarantee** every child Spliterator is exact.
- `SUBSIZED` guarantees every child after `trySplit` is also `SIZED + SUBSIZED` and the post-split sizes sum to the pre-split size.
- `trySplit()` does not always halve; `null` is a valid result.
- Sources **without `SIZED` can still be traversed and counted normally**. Never treat `-1` as “no data”.
- Size metadata helps plan parallel processing, but **does not guarantee performance** and does not protect against unsafe source modifications.
- These contracts date from **Java 8** and remain essential knowledge in modern Java.

### Official references

- [Oracle Java SE 8 — Spliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterator.html)
- [Oracle Java SE 25 — Spliterator: estimateSize, getExactSizeIfKnown, SIZED and SUBSIZED](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html)
- [Oracle Java SE 25 — Spliterators: spliteratorUnknownSize](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterators.html)
- [Oracle Java SE 25 — Stream: count, filter and pipeline contracts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 25 — StreamSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html)
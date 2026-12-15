# Cost of sorted, distinct, skip, and limit in Parallel Streams (Java 8)

The four operations **`sorted`**, **`distinct`**, **`skip`**, and **`limit`** seem simple: sort, remove duplicates, skip a prefix, and take at most a number of elements. However, when using **parallel Streams**, they can incur significant cost because they must **remember state across elements**, maintain **encounter order**, or coordinate multiple tasks to know precisely which elements belong to the result.

This lesson explains **correct behavior under the Java Stream contract**, common costs, how to reorder operations without accidentally changing data meaning, and how to measure performance. All APIs have existed since Java 8 and **still apply in current Java**. It does not use deprecated APIs or a specific implementation quirk as a universal guarantee across all JDKs.

## 1. Background: Parallel Stream does not mean every step is cheaply parallel

A pipeline has the form:

```text
source
  │
  ├─ filter / map        (stateless intermediate operations)
  ├─ sorted              (stateful)
  ├─ distinct            (stateful)
  ├─ skip / limit        (stateful; limit can short-circuit)
  │
  └─ collect / count / forEach / ...   (terminal operation)
```

- **Intermediate operations** like `map`/`filter` return a new Stream; most are evaluated *lazily*, meaning elements are not traversed immediately when declaring the pipeline.
- **Terminal operations** like `collect` trigger processing and return a result.
- **Stateless operations** (typically `map`/`filter`) process an element without needing to remember previously seen elements to know the current result.
- **Stateful operations** require information beyond the current element: `sorted` needs global ordering, `distinct` needs to know which elements were already seen, and `skip`/`limit` need to track position or selected element counts.
- **Parallel Stream** allows the framework to partition data for concurrent processing; it does not guarantee always creating multiple threads, always being faster, or every operation avoiding synchronization/merging overhead.

The decisive factor is often **encounter order**. A source like `List` has an encounter order; operations on ordered streams must uphold guarantees related to that order. For example:

```java
// Inside a method that already has List<Integer> numbers.
List<Integer> page = numbers.parallelStream()
    .skip(100)
    .limit(20)
    .collect(Collectors.toList());
```

If the input is an ordered List, the result must be **the next 20 elements after the first 100** (if the source has enough). The framework is not allowed to pick an arbitrary 20 elements just because it runs in parallel. This can require substantial coordination between processing branches.

## 2. Quick comparison of the four operations

| Operation | Nature | Meaning on ordered streams | Typical cost |
| --- | --- | --- | --- |
| `sorted()` / `sorted(comparator)` | **Stateful** | Returns elements in sorted order; `sorted` is stable for ordered streams | Often must process/sort all input elements; heavy buffering and CPU |
| `distinct()` | **Stateful** | Keeps the **first** occurring element in each equal group per `equals` | Must track seen elements; ordered parallel may need to wait/buffer to preserve stability |
| `skip(n)` | **Stateful** | Skips **exactly the first n elements** in encounter order, or all if fewer than n | Ordered parallel can be expensive because the exact prefix must be determined |
| `limit(n)` | **Short-circuiting stateful** | Takes only **the first n elements**, or fewer if the stream ends earlier | Can stop early, but ordered parallel still must identify the prefix; preceding stateful ops can hinder short-circuiting |

**Note:** The table describes tendencies and semantic constraints, **not hard complexity bounds guaranteed by the API**. Actual performance also depends on the source `Spliterator`, orderedness, data size, JDK implementation, terminal operation, and hardware.

You can visualize it as:

```text
Elements are split across multiple branches:
       A        B        C        D
       │        │        │        │
      map      map      map      map    ← easy to assign independently
       │        │        │        │
       └────────┼────────┼────────┘
                │
          sorted / distinct             ← may need barrier/merging
                │
            skip / limit                ← may need global position knowledge
                │
             final result
```

Not every pipeline creates a barrier at the exact spot shown in the illustration; this is a **mental model**, not a mandatory diagram of how the JDK executes.

## 3. sorted(): may have to wait for the entire dataset to know global order

### 3.1. Semantics

`sorted()` uses natural order; `sorted(comparator)` uses the passed `Comparator`. For ordered streams, sorting is **stable**: elements considered equal by the comparator retain their relative encounter order. For unordered streams, stability is not guaranteed.

Example:

```java
// Illustration in a context where numbers is List<Integer>.
List<Integer> sorted = numbers.parallelStream()
    .sorted()
    .collect(Collectors.toList());
```

The result must be numbers ascending in natural order, even if the pipeline runs in parallel. The comparator must be consistent with business rules and must not depend on mutable state changing during sorting.

### 3.2. Cost

- To know which value comes first, sorting a finite dataset normally requires examining **all elements reaching `sorted`**. With general comparison-based sorting algorithms, CPU cost is typically on the order of `O(n log n)`; do not treat that figure as an exact Java API guarantee.
- Sorting generally requires a **substantial buffer** (usually proportional to element count), causing memory and GC pressure. Parallel sort also incurs work-splitting, synchronization, and merging of sorted chunks.
- `sorted().limit(k)` **does not guarantee** only looking at the first k elements of the source. To find the k smallest elements of **the entire dataset**, later elements generally still must be inspected.
- With an infinite stream, a global sort before limiting may never produce a result; do not use `sorted().limit(k)` on an infinite source without an appropriate finite bound **before** `sorted`.
- If elements lack a valid natural ordering, `sorted()` may throw `ClassCastException`; unhandled comparators or null data can also cause errors. Define ordering and null rules clearly.

### 3.3. Choosing for the actual requirement

If the requirement is "**k smallest/largest elements of the entire source**", `sorted().limit(k)` expresses the semantics correctly but can be memory-intensive. With very large datasets and small k, consider a **top-k algorithm using a heap of size k** or a specialized tool, then sort those k results for display. That is a **different algorithm that must be tested**, not a guarantee that Stream automatically uses a top-k heap.

If the requirement is only "**sort the first k elements of the source**", place `limit(k).sorted()`. However, **this result differs** from global top-k, because elements beyond position k are discarded before sorting.

If initial data is already appropriately ordered and contracts permit, avoid unnecessary repeated sorting. For integers, consider primitive streams (`IntStream`, `LongStream`, `DoubleStream`) when suitable to reduce boxing; still measure real performance.

## 4. distinct(): deduplication can come at an ordering price

### 4.1. distinct differs from sorted

`distinct()` keeps each **unique value per `Object.equals`** once, without requiring sorting. On an ordered stream, `distinct` is **stable** deduplication: it keeps the first encountered element of each equal group.

Example:

```text
Source:                  [9, 3, 9, 1, 5, 3, 7]
distinct (ordered):      [9, 3, 1, 5, 7]
sorted:                  [1, 3, 3, 5, 7, 9, 9]
sorted + distinct:       [1, 3, 5, 7, 9]
```

Note that `distinct` **does not** use `sorted`'s comparator to decide duplicates. Two objects are only deduplicated when they are equal according to `equals`. If you want "deduplicate by a business key" (e.g., case-insensitive email), define an appropriate transformation or record-retention rule; do not assume `distinct` acts like a built-in `distinctByKey` in Java 8.

### 4.2. Cost of ordered parallel distinct

To both deduplicate and keep **the first element in encounter order**, results of an earlier branch can determine whether an element in a later branch must be kept or dropped. Therefore, `distinct()` on an ordered parallel pipeline can require **significant cross-branch coordination, barriers, and buffering**, as described in Java Stream documentation.

- With `n` elements and `u` distinct values, deduplication generally needs to track up to `u` seen keys/values; memory can grow sharply when almost every element is unique.
- The quality of `equals`/`hashCode` matters; both methods must obey their contract and objects must not be mutated so that equality/hash changes mid-collection.
- If element retention order is not needed, `unordered()` can be used **when consistent with business contracts**; by dropping encounter-order stability, the framework gets more room to optimize.
- Do not assume `unordered().distinct()` is faster on every dataset; this must be measured.

### 4.3. When can unordered() be used safely?

If the result requires **a set of unique values** without caring about encounter order or "the first record" among equivalent records, a pipeline like this can fit:

```java
// Illustration: words is a validated List<String>.
Set<String> unique = words.parallelStream()
    .unordered()
    .distinct()
    .collect(Collectors.toSet());
```

However, if downstream has `limit(5)` and the user wants **the first five unique values**, dropping order can **change which elements get selected**. Do not optimize with `unordered()` when selection depends on position.

## 5. skip(n) and limit(n): the cost lies in determining the slice

### 5.1. skip(n)

On an ordered stream, `skip(n)` must drop **exactly the first n elements**, if enough exist; if the source has fewer than n elements, the result is empty. On an ordered parallel stream, identifying which elements fall within **the first n positions** can take heavy coordination effort.

Example:

```text
Source:               [A, B, C, D, E, F]
skip(2):              [C, D, E, F]
skip(2).limit(3):     [C, D, E]
```

**Do not assert that `skip(n)` always has to read or buffer all n elements** in every case. With sized sources that support positional splitting (e.g., certain `Spliterator`s reporting `SIZED`/`SUBSIZED`), the implementation can optimize significantly. Yet on an ordered source that is hard to split by position, especially after `filter`, `skip(n)` can be expensive.

`skip(0)` skips no elements. `skip(-1)` throws `IllegalArgumentException`. For deep pagination, skipping many elements per query can be inefficient; consider designing an index-accessible source or using cursor/keyset pagination at the storage layer instead of assuming Stream can jump to arbitrary positions.

### 5.2. limit(n)

`limit(n)` is a **short-circuiting stateful intermediate operation**: when only n results are needed, the pipeline can stop traversing earlier than processing the whole source.

Example:

```java
// Illustration: orders is List<Order>, predicate already exists.
List<Order> firstPage = orders.stream()
    .filter(predicate)
    .limit(20)
    .collect(Collectors.toList());
```

On an ordered stream, that is **the first 20 elements after filtering**. When running in parallel, this "first" meaning must be preserved, which can incur coordination overhead. If `sorted()` precedes it, global sorting cost can prevent taking advantage of most early termination. With `distinct()` on an ordered parallel stream, the constraint of choosing the first distinct elements must still be maintained.

`limit(0)` yields an empty stream. `limit(-1)` throws `IllegalArgumentException`. If the source is unordered and the application accepts **any n elements**, `unordered().limit(n)` may allow less constrained execution, though no promise is made about which set of elements will be chosen.

### 5.3. Combining skip and limit: order matters

```java
// Illustration: source is an ordered List<T>.
List<T> page = source.parallelStream()
    .skip(offset)
    .limit(pageSize)
    .collect(Collectors.toList());
```

This is **pagination in encounter order**. With a filtered or sorted source, the "page" is computed **after those operations**. If you move `skip`/`limit` before `filter` or `sorted`, you may be expressing a completely different question.

Result count formula for a finite source with `m` elements, `skip(n)`, and `limit(k)`, with `n,k ≥ 0`: at most `min(k, max(m - n, 0))` elements are returned. The formula only describes **quantity**; on an ordered stream, elements must appear in exact positions.

## 6. Runnable example: operation order changes even the result

The example below uses the same source list and **parallel Stream** to clearly show costs that cannot be optimized by arbitrarily swapping operations.

File **`StreamCostsDemo.java`** (Java 8 or later):

```java
import java.util.*;
import java.util.stream.*;

public class StreamCostsDemo {
    public static void main(String[] args) {
        List<Integer> values =
            Arrays.asList(9, 3, 9, 1, 5, 3, 7, 2, 7, 4);

        List<Integer> unique = values.parallelStream()
            .distinct().collect(Collectors.toList());

        List<Integer> ascending = values.parallelStream()
            .sorted().collect(Collectors.toList());

        List<Integer> page = values.parallelStream()
            .sorted().distinct().skip(2).limit(3)
            .collect(Collectors.toList());

        List<Integer> limitThenSort = values.parallelStream()
            .limit(4).sorted().collect(Collectors.toList());

        List<Integer> sortThenLimit = values.parallelStream()
            .sorted().limit(4).collect(Collectors.toList());

        List<Integer> distinctThenLimit = values.parallelStream()
            .distinct().limit(4).collect(Collectors.toList());

        List<Integer> limitThenDistinct = values.parallelStream()
            .limit(4).distinct().collect(Collectors.toList());

        List<Integer> top3 = values.parallelStream()
            .sorted(Comparator.reverseOrder()).limit(3)
            .collect(Collectors.toList());

        List<Integer> top3Unique = values.parallelStream()
            .distinct().sorted(Comparator.reverseOrder()).limit(3)
            .collect(Collectors.toList());

        System.out.println("unique=" + unique);
        System.out.println("ascending=" + ascending);
        System.out.println("page=" + page);
        System.out.println("limitThenSort=" + limitThenSort);
        System.out.println("sortThenLimit=" + sortThenLimit);
        System.out.println("distinctThenLimit=" + distinctThenLimit);
        System.out.println("limitThenDistinct=" + limitThenDistinct);
        System.out.println("top3=" + top3);
        System.out.println("top3Unique=" + top3Unique);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 StreamCostsDemo.java
java StreamCostsDemo
```

Exact output:

```text
unique=[9, 3, 1, 5, 7, 2, 4]
ascending=[1, 2, 3, 3, 4, 5, 7, 7, 9, 9]
page=[3, 4, 5]
limitThenSort=[1, 3, 9, 9]
sortThenLimit=[1, 2, 3, 3]
distinctThenLimit=[9, 3, 1, 5]
limitThenDistinct=[9, 3, 1]
top3=[9, 9, 7]
top3Unique=[9, 7, 5]
```

**Analysis:**

1. `distinct()` preserves the first encountered value of each equal group in the ordered `List` source: `[9,3,1,5,7,2,4]`, not an ascending list.
2. `sorted()` sorts all elements, still keeping duplicate records.
3. `sorted().distinct().skip(2).limit(3)` builds the ascending set `[1,2,3,4,5,7,9]`, skips the first two elements, and takes `[3,4,5]`.
4. `limit(4).sorted()` sorts only **the first four elements of the source** `[9,3,9,1]`, returning `[1,3,9,9]`; `sorted().limit(4)` takes **the four smallest elements across the entire source**, returning `[1,2,3,3]`.
5. `distinct().limit(4)` takes **the first four distinct values**; `limit(4).distinct()` deduplicates only **within the first four elements** and can return fewer than four values.
6. `sorted(reverseOrder()).limit(3)` keeps duplicates because it is the **top 3 records**; `distinct().sorted(reverseOrder()).limit(3)` is the **top 3 distinct values**.

All streams in the program are **created fresh** via `values.parallelStream()`. Do not reuse the same `Stream` object after a terminal operation because a consumed Stream cannot be reused.

## 7. unordered(): relaxing constraints when the result allows, not a speedup switch

`BaseStream.unordered()` instructs the pipeline to drop encounter-order requirements if any exist. It is **not** a "random shuffle" command and does not guarantee the result is actually reordered. Its goal is to allow the framework not to maintain an ordering requirement that does not matter to the application.

Dropping order can help stateful operations specifically like `distinct`, `skip`, and `limit` on parallel Streams, **but only when changing which elements are selected or display order does not violate business logic**.

File **`UnorderedSafetyDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class UnorderedSafetyDemo {
    public static void main(String[] args) {
        List<String> words =
            Arrays.asList("b", "a", "b", "c", "a", "d", "e", "c");

        List<String> orderedDistinct = words.parallelStream()
            .distinct().collect(Collectors.toList());

        Set<String> left = words.parallelStream()
            .distinct().collect(Collectors.toSet());

        Set<String> right = words.parallelStream()
            .unordered().distinct().collect(Collectors.toSet());

        long limitedCount = IntStream.range(0, 1000)
            .parallel().unordered().limit(10).count();

        long skippedCount = IntStream.range(0, 1000)
            .parallel().unordered().skip(10).count();

        System.out.println("orderedDistinct=" + orderedDistinct);
        System.out.println("sameUniqueSet=" + left.equals(right));
        System.out.println("unorderedLimitedCount=" + limitedCount);
        System.out.println("unorderedSkippedCount=" + skippedCount);
    }
}
```

```bash
javac -encoding UTF-8 UnorderedSafetyDemo.java
java UnorderedSafetyDemo
```

```text
orderedDistinct=[b, a, c, d, e]
sameUniqueSet=true
unorderedLimitedCount=10
unorderedSkippedCount=990
```

Why print only the counts for the last two operations? With an unordered stream, `limit(10)` can pick **any ten elements**, and `skip(10)` can drop **any ten elements**. With `IntStream.range(0,1000)` having 1,000 distinct elements, the remaining counts are 10 and 990 respectively; **there is no specific guarantee on the identities** of the ten selected/dropped elements. A test asserting `[0,1,...,9]` after `unordered().limit(10)` is wrong under the contract.

In contrast, `orderedDistinct` preserves the first appearance per `List` order, so it has a deterministic result. Comparing two sets `left` and `right` with `Set.equals` is appropriate when the requirement is only **the set of unique strings**, not order.

**Do not use `unordered()`** for position-based paging, business-ordered top-k, or taking "the first n records". Even if trial runs happen to return the same order, do not turn an implementation artifact into an API guarantee.

## 8. Testing slice preservation under ordered parallel execution

With an encounter-ordered `List` source, `parallelStream().skip(n).limit(k)` must preserve **the same slice** as `stream().skip(n).limit(k)` when source and pipeline are equivalent and side-effect-free.

Standalone file **`OrderedSliceDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class OrderedSliceDemo {
    public static void main(String[] args) {
        List<Integer> values = IntStream.rangeClosed(1, 10)
            .boxed().collect(Collectors.toList());

        List<Integer> sequential = values.stream()
            .skip(3).limit(4).collect(Collectors.toList());

        List<Integer> parallel = values.parallelStream()
            .skip(3).limit(4).collect(Collectors.toList());

        if (!sequential.equals(parallel)) {
            throw new AssertionError("ordered parallel slice differs");
        }

        System.out.println("sequentialSlice=" + sequential);
        System.out.println("parallelSlice=" + parallel);
        System.out.println("same=" + sequential.equals(parallel));
    }
}
```

```bash
javac -encoding UTF-8 OrderedSliceDemo.java
java OrderedSliceDemo
```

```text
sequentialSlice=[4, 5, 6, 7]
parallelSlice=[4, 5, 6, 7]
same=true
```

This tests **correctness**, not whether the parallel pipeline is cheap or expensive. With only ten elements, parallel generally brings no benefit; do not put `parallelStream()` in code just because it exists.

## 9. Where should operations be placed to cut cost without changing meaning?

The cost of stateful operations depends heavily on **how much data must pass through them**. However, not every reordering preserves the result.

### 9.1. Filter early if the condition is independent and matches business logic

```java
// Illustration, not a standalone program; values/predicate already exist.
List<Integer> filteredSorted = values.stream()
    .filter(predicate)
    .sorted()
    .collect(Collectors.toList());
```

If you only need to sort values satisfying the predicate, filtering beforehand can reduce the set size that must be sorted. However:

```java
// DIFFERENT MEANING if filter can exclude elements inside top-k:
values.stream().sorted().limit(10).filter(predicate);
values.stream().filter(predicate).sorted().limit(10);
```

The first line is "filter among the ten smallest elements of the whole source"; the second is "the ten smallest elements **that satisfy the condition**". Do not swap them just hoping it runs faster.

### 9.2. distinct before sorted when operating on values properly

With data like the `Integer`s in the example, if you only need **distinct values sorted ascending**, you can use:

```java
// Keep unique values before sorting.
values.stream().distinct().sorted().collect(Collectors.toList());
```

If there are many duplicates, the number of elements reaching `sorted` can drop. However, `distinct` still needs memory to track duplicates, and `sorted` still costs over the remaining elements; measure on real data.

With complex objects, `distinct` relies on `equals` while `sorted(comparator)` relies on a Comparator. When the comparator is inconsistent with `equals` or representative-retention logic depends on order, do not equate the two operations or arbitrarily swap them without testing results.

### 9.3. Do not swap limit and sorted if global top-k is needed

| Business question | Semantically correct pipeline |
| --- | --- |
| "Give me the 10 smallest numbers **across the entire dataset**." | `sorted().limit(10)` |
| "Take the first 10 numbers from the source, then sort them." | `limit(10).sorted()` |
| "Get the 10 largest **distinct values**." | `distinct().sorted(reverseOrder()).limit(10)` |
| "Get the 10 highest-value records, **allowing duplicates**." | `sorted(reverseOrder()).limit(10)` |
| "Get page p after sorting the entire source." | `sorted().skip(offset).limit(pageSize)` |
| "Get p elements after offset in input order." | `skip(offset).limit(p)` on an ordered stream |

A trustworthy optimization must **preserve the business description in the left column**. Comparing only result counts is insufficient: two pipelines both return 10 elements, yet they are **10 different elements**.

### 9.4. Can sorted be omitted?

Only when upstream **already satisfies** the required order and that condition is preserved through transformations. For example, an already ascending list followed by a pure `filter` that does not alter order and `limit` taking a prefix needs no extra `sorted`. However, after a `map` that alters sort keys, you cannot assume the result remains ordered by the new criterion.

Do not use `unordered()` after `sorted()` if the next step needs to keep "the first element in sorted order"; doing so throws away the guarantee you just paid to create.

## 10. Relative cost by data shape

Let:

- `n` = number of elements reaching a stateful operation.
- `u` = number of distinct values under `equals`.
- `k` = number of elements desired from `limit(k)`.
- `s` = number of elements to skip from `skip(s)`.

| Scenario | Potential bottleneck | Option to evaluate |
| --- | --- | --- |
| Large `n`, almost all values distinct | `distinct` must track many values | Is deduplication really needed? Ensure uniqueness at source if appropriate |
| Large `n`, only `u` distinct values | `distinct` uses state but can shrink input to sort | Consider `distinct` before `sorted` when meaning is unchanged |
| `sorted().limit(k)` with `k << n` | Sorting whole source for a small result | Custom top-k algorithm or database optimization |
| Very large `skip(s)` | Skipping many elements, especially ordered parallel | Indexed source, seek/cursor, or data-layer pagination |
| Small `limit(k)`, no upstream barrier | Potential for early short-circuit | Place `limit` at valid position without altering semantics |
| Ordered parallel `distinct` | Coordination to keep first occurrence | Use `unordered` only if contract needs neither order nor first representative |
| Ordered parallel `skip/limit` | Coordination to find exact prefix | Compare with sequential stream, preserve meaning before optimizing |
| Very small data or cheap mapper | Scheduling/merging may exceed compute | Start sequential, measure before using parallel |
| Poorly splittable source | Unbalanced branches or heavy coordination | Check `Spliterator` and source characteristics |

**Important:** `O(n log n)`, `O(u)`, or "barrier" are models for thinking about typical cost, not substitutes for profiling. For instance, `skip` on an index-splittable source can be optimized much better than skipping element by element; conversely, a preceding `filter` can prevent result positions from being computed directly from source indices. These details change performance **without changing semantics**.

## 11. When should parallelStream() be used?

A sound decision weighs simultaneously:

1. **Workload and per-element processing cost:** pure CPU-heavy mapper/filter and sufficiently large data are better candidates than ultra-cheap mappers.
2. **Source structure:** arrays, `ArrayList`, and `IntStream.range` usually split better than hard-to-split sources; `Spliterator` characteristics affect how the framework runs.
3. **Proportion of stateful operations:** many `sorted`/`distinct`/`skip`/`limit` steps can let merging or synchronization outweigh parallel processing gains.
4. **Encounter-order preservation:** if "first", pagination, or exact display order is needed, that constraint may outweigh raw speed.
5. **Function purity:** predicates/mappers/comparators should **have no side effects** introducing order dependency or unsynchronized shared state.
6. **System resources:** parallel Streams can share processing resources with other tasks; increased CPU/memory-bandwidth load or GC can slow down the serving system.
7. **Measurements on representative data:** measure throughput/latency and allocation on the actual deployed case, not from a ten-element example.

Parallel fits certain workloads, **not as a default choice**. Sometimes sequential `stream().filter(...).limit(...)` is clearer and faster than a parallel pipeline with multiple stateful stages.

## 12. Proper performance measurement: measure cost, not intuition

To answer "is `distinct` on an ordered parallel pipeline expensive?" or "does switching to `unordered()` help?", run a controlled experiment:

- **Same source and valid output:** compare `stream()` and `parallelStream()` on equivalent datasets; verify result sets, not just timing.
- **Vary sizes:** test small, medium, and large n; separate cases where k is tiny relative to n vs. k close to n.
- **Vary distributions:** nearly all unique data vs. heavily duplicated data; already sorted vs. reversed; vary `skip` offset.
- **Vary ordering and source types:** `ArrayList`, arrays, primitive ranges, and differently splittable sources can behave differently.
- **Observe time, memory, and GC:** `sorted`/`distinct` can raise allocation or peak memory; measuring only total milliseconds can hide memory risks.
- **Warm-up, multiple forks, and stable configuration:** JIT, GC, and CPU contention affect measurements. Use a Java benchmark framework like **JMH** for serious microbenchmarks; avoid optimization decisions based on one `System.nanoTime()` call.
- **Avoid measuring pipelines optimized away:** if only calling `count()` on a sized source, the JDK can deduce the result without running some intermediate operations. Do not use `peek` with side effects to conclude every element was processed. Consume results in a way that preserves the work being evaluated and ensures benchmarks do not suffer dead-code elimination.
- **Measure in a realistic environment:** core count, concurrency level, and shared workloads decide the benefit. Do not extrapolate an idle dev machine into guaranteed speedups on a loaded service.

**Do not state numbers like "x times faster" without actual measurements.** This lesson provides cost factors and semantics-verifying code; it does not claim universal benchmark numbers across all JDKs or datasets.

## 13. Common mistakes and fixes

| Mistake | Why it is dangerous | Right approach |
| --- | --- | --- |
| Adding `parallelStream()` assuming "always faster" | Split/merge overhead, barriers, order coordination | Measure sequential and parallel on real data |
| Using `sorted().limit(k)` thinking only k elements are sorted | Global sort may need all inputs | If sorting only prefix, use `limit(k).sorted()`; if top-k is needed, keep semantics or use a dedicated algorithm |
| Changing `sorted().limit(k)` to `limit(k).sorted()` without checking | Replaces global top-k with prefix sort | Restate business requirement before changing |
| Using `distinct()` to sort | `distinct` only deduplicates | Add `sorted` when order is needed |
| Using `distinct()` with objects having broken `equals/hashCode` | Drops or keeps wrong elements | Define a stable equality contract |
| Assuming `distinct` uses a comparator | Comparator does not decide duplicates | Use `equals` or design explicit key-based distinct |
| Adding `unordered()` before `limit` when needing "first n" | Can select a different set of elements | Keep ordered pipeline |
| Using `unordered()` after `sorted()` then taking a page | Loses sorted prefix guarantee | Do not drop order if paging depends on position |
| Moving `filter` after `limit` hoping to do less work | May get fewer than k valid elements | `filter(...).limit(k)` if k qualifying records are needed |
| Repeatedly using `skip` with huge offsets | Wastes effort traversing prefixes repeatedly | Use index/cursor pagination at the source when appropriate |
| Assuming iteration order of `Collectors.toSet()` | Set does not guarantee display order | Use an ordered collection by contract, or sort before output |
| Measuring with `count()` plus side-effect `peek` | Runtime may skip unnecessary steps for count | Test real results and use valid benchmarks |
| Mutating external list/map via `parallelStream().forEach` | Races, unspecified order | Accumulate with an appropriate collector or valid concurrent structure |

## 14. Practice exercises

**Exercise 1 — Two different questions.** Given source `[8, 1, 7, 2, 6, 3]`, determine the results:

```java
// Illustrative snippet: numbers holds the list above.
numbers.stream().sorted().limit(3).collect(Collectors.toList());
numbers.stream().limit(3).sorted().collect(Collectors.toList());
```

**Answer:** First line `[1,2,3]` (three smallest values across the whole dataset); second line `[1,7,8]` (sorting the first three elements). One swap changes the business meaning.

**Exercise 2 — Keeping the first n distinct values.** Given list `[A,A,B,C,B,D,E]`. Compare `distinct().limit(3)` with `limit(3).distinct()`.

**Answer:** `distinct().limit(3)` → `[A,B,C]`; `limit(3).distinct()` → `[A,B]`. The latter may return fewer than three values.

**Exercise 3 — When to drop ordering?** A report only needs **the count of unique codes** in a dataset, without needing the first representative or order.

**Hint:** `parallelStream().unordered().distinct().count()` can be semantically valid, but performance must be compared with sequential rather than assuming it is faster.

**Exercise 4 — Paginating a sorted dataset.** You want the page containing records at positions 41–60 (1-based) after sorting by ascending score.

**Hint:** `sorted(comparator).skip(40).limit(20)`. If you only want any 20 records, that is a different problem and sorting may not be needed.

**Exercise 5 — What benchmark metrics are needed?** Compare `ordered parallel distinct` and `unordered parallel distinct` when the source has one million elements and 100 distinct values.

**Guided answer:** verify both outputs as value sets, measure multiple runs and source sizes, duplicate distribution, allocation, peak memory, GC, core count, and throughput; do not compare a single wall-clock run. If downstream still has `limit`/`skip` and needs the exact first elements, **do not drop order** to benchmark them as equivalent algorithms.

## 15. Self-check questions

**1. Why can `sorted()` prevent a downstream `limit(k)` from short-circuiting as expected?**  
Because `sorted` must establish global ordering across upstream elements. Top-k results cannot be deduced by inspecting any arbitrary first k elements.

**2. Which element among equal values does `distinct()` retain on an ordered parallel Stream?**  
The first element encountered in encounter order. This stability guarantee contributes to coordination and buffering overhead.

**3. Does `unordered()` randomly shuffle a Stream?**  
No. It **drops the ordering constraint**, without promising shuffling. The result may happen to look identical to the ordered version on a run.

**4. What does `skip(100).limit(20)` mean on a List?**  
Skip the first 100 elements in encounter order, then take at most the next 20 elements. On an ordered parallel Stream, positional semantics must still be preserved.

**5. Why is `limit(10).sorted()` usually not the global smallest top-10 of the source?**  
Because only the first ten elements **of the source** reach sorted; smaller elements appearing later are never examined.

**6. Is `distinct().sorted()` always identical to `sorted().distinct()`?**  
Do not assert this unconditionally for all object types/comparators and representative-retention requirements. For `Integer` and natural order in this lesson, they can yield the same sorted unique sequence; however, when `equals` and Comparator have different meanings, evaluate the business contract.

**7. Can you use `unordered().limit(10)` and report it as "the first 10 records"?**  
No. With an unordered stream, the identity of selected elements has no prefix guarantee from an ordered source.

**8. Why doesn't a fast parallel Stream with `map` prove `sorted().distinct().skip().limit()` is also fast?**  
Because `map` typically processes each element independently; the other four operations are stateful and may need to inspect many elements or coordinate ordering before emitting results.

## Official reference documentation

- [Java SE 8 — Stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): `sorted`, `distinct`, `skip`, `limit`; special notes on **ordered parallel pipelines**, statefulness, buffering, and using `unordered()`.
- [Java SE 8 — java.util.stream](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/package-summary.html): laziness, stateless/stateful operations, encounter order, parallelism, and reducing mutable state.
- [Java SE 8 — BaseStream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/BaseStream.html): `parallel`, `sequential`, `unordered`, and checking pipeline parallelism.
- [Java SE 8 — Spliterator](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/Spliterator.html): `ORDERED`, `SIZED`, `SUBSIZED`, and source characteristics enabling data splitting.
- [Java SE 8 — Collectors](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/Collectors.html): collecting pipeline results and collection contracts.

**Takeaway:** `sorted` and `distinct` require global state or coordination; `skip`/`limit` on ordered parallel Streams must respect exact prefixes. **Keep semantics right first, optimize second**: filter early when appropriate, drop order only when permitted, measure on representative data, and use another structure/algorithm if deep pagination or large top-k is truly needed.

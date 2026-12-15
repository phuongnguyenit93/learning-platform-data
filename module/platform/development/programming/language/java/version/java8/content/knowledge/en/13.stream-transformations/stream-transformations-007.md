# `limit`, `skip`, and Encounter-Order Cost in Java Streams

`Stream.limit(long maxSize)` and `Stream.skip(long n)` are two **intermediate operations** available since Java 8 and still supported in current Java. They let you **take the first several elements** or **discard the first several elements** of a Stream. Combined, they form a *slicing* tool used in pagination, sampling, positional windowing, and capping output size.

However, the meaning of "first" is only clear when a Stream has an **encounter order**. On an ordered parallel Stream, determining the exact elements belonging to the prefix or to be skipped can incur coordination overhead, state maintenance, and significant buffering. This is why Java documentation emphasizes that `limit` and `skip` **are generally cheap on sequential pipelines**, yet **can be expensive on ordered parallel pipelines**, especially when the counts to take or skip are large.

This lesson distinguishes API semantics from potential optimizations, explains when `unordered()` or `sequential()` may be used, covers pipeline operation ordering, stable pagination, infinite Stream handling, and how to write tests without depending on internal algorithms.

## 1. Exact Definitions

### 1.1. `limit`: Retain at Most `n` Elements

~~~java
Stream<T> first = source.limit(maxSize);
~~~

This is an **illustrative usage signature**. For `maxSize >= 0`, the result has length **at most `maxSize`**. If the source has fewer elements than the limit, all are taken; if the source has more elements and has an encounter order, the result is **the first `maxSize` elements in that order**.

Example:

~~~java
List<String> names = List.of("A", "B", "C", "D", "E");

List<String> firstThree = names.stream()
        .limit(3)
        .toList();
// [A, B, C]
~~~

The snippet above runs inside a method with `import java.util.*;`. `toList()` was added in Java 16 and is used in JDK 17+ examples; **`limit` itself has existed since Java 8**. If a real project compiles on Java 8, end with `collect(Collectors.toList())` instead of `toList()`.

`limit(0)` yields a Stream with zero result elements. `limit(100)` on a 5-element source does not invent extra dummy elements; it retains the 5 existing elements.

`limit` is a **short-circuiting stateful intermediate operation**: it allows the pipeline to stop consuming the source early once enough results are obtained. This is **not a guarantee** that every source, every pipeline, and every parallel mode touches strictly `n` source elements; steps like `filter`, `flatMap`, `sorted`, or parallel execution may consume or buffer more.

### 1.2. `skip`: Discard the First `n` Elements

~~~java
Stream<T> remaining = source.skip(n);
~~~

For `n >= 0`, `skip(n)` discards **the first `n` elements of the Stream at the position where it is called** and passes along the rest. If the source has fewer than `n` elements, the result is empty.

~~~java
List<String> names = List.of("A", "B", "C", "D", "E");

List<String> afterTwo = names.stream()
        .skip(2)
        .toList();
// [C, D, E]
~~~

`skip(0)` discards nothing; `skip(99)` on a 5-element list returns an empty Stream. `skip` is a **stateful intermediate operation**, yet **not classified as short-circuiting** like `limit`: to yield the remainder of the source, it must discard the first `n` elements before forwarding subsequent ones.

Do not assume `skip(n)` always makes strictly `n` calls to a mapper or source iterator: implementations can optimize when the source provides size/splitting metadata. Verify **output elements**, not internal callback counts.

### 1.3. Basic Scenario Table

Suppose an **ordered** Stream contains `[A, B, C, D, E, F]`.

| Expression | Result | Why |
|---|---|---|
| `limit(3)` | `[A, B, C]` | Keep the first three elements |
| `skip(2)` | `[C, D, E, F]` | Skip A and B |
| `skip(2).limit(3)` | `[C, D, E]` | Skip two, then keep three |
| `limit(3).skip(2)` | `[C]` | Keep A, B, C, then skip A, B |
| `limit(0)` | `[]` | Limit is zero |
| `skip(0)` | `[A, B, C, D, E, F]` | Skip zero elements |
| `skip(99)` | `[]` | Skip count exceeds element count |
| `limit(99)` | `[A, B, C, D, E, F]` | Does not add elements beyond source |

**Note:** `limit` and `skip` return **new Streams** to continue building the pipeline. They do not mutate the source `List` or array. A terminal operation like `toList()`, `collect(...)`, `count()`, or `forEach(...)` triggers pipeline traversal. Once consumed by a terminal operation, a Stream cannot be reused.

## 2. Order of `limit` and `skip` Changes Meaning

The order of intermediate operations is part of the pipeline contract.

### 2.1. Skip First, Take Later: Pagination Pattern

~~~java
List<String> page = names.stream()
        .skip(2)
        .limit(3)
        .toList();
// [C, D, E]
~~~

We ask to discard the first 2 elements of the ordered list, and then take at most 3 elements. This is the common slicing pattern.

### 2.2. Take First, Skip Later: Sub-Slice Inside a Prefix

~~~java
List<String> tailOfPrefix = names.stream()
        .limit(3)
        .skip(2)
        .toList();
// [C]
~~~

The first call narrows the source down to `[A,B,C]`; the next step discards A and B, leaving only C. This expression **is not equivalent** to `skip(2).limit(3)`.

### 2.3. Index Illustration

~~~text
Source:    index 0  1  2  3  4  5
                 A  B  C  D  E  F

skip(2):         [C  D  E  F]
limit(3):        [C  D  E]          -> 3-element page

limit(3):  [A  B  C]
skip(2):         [C]               -> one element
~~~

In some cases, consecutive slicing operations may be fused internally; **do not rely on** the JVM always combining them in a specific way. Writing with explicit intent makes code reviews and tests easier.

## 3. Encounter Order: Where Does "First" Come From?

**Encounter order** is the element order defined by the source and pipeline stages, not the order in which threads finish work. A Stream may **have or lack** an encounter order.

Common source examples:

- `List.stream()`: has encounter order matching List order.
- `Arrays.stream(array)`: has encounter order matching array indices.
- `IntStream.range(start, end)`: has ascending encounter order.
- `Stream.iterate(...)`: has encounter order defined by element generation sequence.
- `HashSet.stream()`: no encounter order is guaranteed by `HashSet`.
- `Stream.generate(supplier)`: documented as an **infinite, sequential, unordered** Stream.
- `sorted()`: establishes an encounter order based on the comparator.
- `unordered()`: removes the pipeline's requirement to preserve encounter order; **does not shuffle elements**.

Key point: **`parallel()` does not automatically erase encounter order**. Calling `parallelStream()` on an ordered List still yields an ordered source; e.g., `list.parallelStream().limit(3).toList()` must retain the exact first three elements in encounter order.

### 3.1. What Does an Ordered Stream Guarantee?

Suppose:

~~~java
List<Integer> result = IntStream.range(0, 20)
        .parallel()
        .skip(7)
        .limit(5)
        .boxed()
        .toList();
// [7, 8, 9, 10, 11]
~~~

This JDK 17+ snippet runs inside a method with `import java.util.stream.*;`. Even though the framework can use multiple threads and compute out of chronological order, **the element set and result order** must match `[7,8,9,10,11]` because the pipeline has encounter order.

This **does not mean** each `map` or `peek` invocation happens in the order 7, 8, 9, ... on the same thread. Java can apply operators across multiple branches while reconstructing ordered output.

### 3.2. Which Elements Can an Unordered Stream Pick?

~~~java
long count = IntStream.range(0, 100)
        .parallel()
        .unordered()
        .limit(7)
        .count();
// 7
~~~

`limit(7)` on an unordered source only requires **at most 7 elements**; with 100 elements in the example, the count is 7. **Do not assume those elements are `0,1,2,3,4,5,6`**. An implementation may happen to return those numbers on one run, yet that **is not contracted** once the ordering constraint is removed.

Similarly:

~~~java
long count = IntStream.range(0, 100)
        .parallel()
        .unordered()
        .skip(90)
        .limit(3)
        .count();
// 3
~~~

Out of 100 elements, skipping 90 leaves 10 elements, and then 3 are taken. However, **you must not assert that the skipped elements were `0..89`**. If you need "skip the first 90 rows of a stable list," **never use `unordered()`**.

### 3.3. Unordered Is Not Shuffle

`unordered()` is a declaration that downstream algorithms **do not need to maintain encounter order**. It does not force data to be shuffled, does not guarantee randomness, does not sample uniformly, and does not produce different combinations across runs.

If you need random sampling with well-defined probabilities, use a proper sampling algorithm; `unordered().limit(k)` **is not** statistically guaranteed random sampling. It merely enables optimizations when **order does not matter**.

If you call `unordered()` and then run `sorted()` before `limit`, `sorted()` reintroduces an ordering constraint on the data; do not assume adding `unordered` anywhere always makes a pipeline cheaper.

## 4. Why Can `limit`/`skip` Be Expensive on Ordered Parallel Streams?

According to the Oracle Java API, both `limit` and `skip` carry API notes regarding cost in **ordered parallel pipelines**, especially when `n` is large.

### 4.1. `limit`: Keeping Exactly the *First n Elements*

In parallel execution, branches can produce results at different speeds. However, on an ordered Stream, `limit(n)` **cannot simply take whichever `n` elements finish first**: it must pick the exact first `n` elements in encounter order.

Example:

~~~java
IntStream.range(0, 1_000_000)
        .parallel()
        .limit(100)
        .toArray();
~~~

The result must be strictly `0..99` in order. If later branches finish faster than the first branch, the implementation still must respect the boundary of the initial prefix; depending on source and pipeline, this can incur **coordination, split management, data buffering, or reduced parallelism**.

Do not conclude that every call traverses all 1 million elements. On `SIZED`/`SUBSIZED` sources like an integer range or array, the JDK can determine boundaries without traversing everything sequentially. **Actual cost depends on the source, pipeline, and implementation.**

### 4.2. `skip`: Discarding the Exact Initial Prefix

~~~java
IntStream.range(0, 1_000_000)
        .parallel()
        .skip(900_000)
        .limit(10)
        .toArray();
~~~

Under encounter order, the 10 elements to take are `900000..900009`. You cannot arbitrarily discard any 900,000 elements. To produce the right result, the pipeline must track the boundary between skipped and retained data.

Sequentially on a sequential source, `skip(n)` typically must step through elements before the output position, which can take time for deep offsets. However, splittable sources with exact known sizes can be optimized; avoid making absolute claims that `skip(n)` on every source has complexity strictly equal to `n` mapper invocations.

**Point to remember:** cost comes not from the `skip` syntax, but from the requirement "discard the exact first `n` elements" in an ordered pipeline, especially when splitting work across multiple branches.

### 4.3. Cases That Tend to Increase Cost

| Pipeline | Key Consideration | What to Consider |
|---|---|---|
| Ordered sequential + `limit(n)` | Usually cheap; can stop once `n` outputs are produced | Keep sequential for small workloads |
| Ordered sequential + `skip(n)` | Must step past skipped prefix unless source optimizes | Avoid very deep offsets on costly sources |
| Ordered parallel + `limit(n)` | Must preserve ordered prefix; may coordinate/buffer | Measure performance; consider sequential if needed |
| Ordered parallel + `skip(n)` | Must identify exact skipped prefix | Measure memory/time; consider direct-access sources |
| Unordered parallel + `limit(n)` | Allowed to pick any `n` elements regardless of start position | Use only when any `n` elements are valid |
| Unordered parallel + `skip(n)` | Allowed to drop any `n` elements | Do not use for positional offsets |
| `sorted()` before slicing | Usually must process data to establish sort order | Do not expect `limit` to eliminate all sorting cost |
| `filter()` before slicing | May need to inspect more than `n` source elements | Consider filter selectivity and pipeline meaning |

These are **performance guidelines**, not rigid complexity formulas for every implementation. Data source, element count, `SIZED`/`SUBSIZED` flags, per-element cost, thread scheduling, and memory all affect measured results.

### 4.4. `SIZED`/`SUBSIZED` Helps, Yet Is Not a "Free Guarantee"

A `SIZED` `Spliterator` reports exact element counts, and `SUBSIZED` provides sizes after splits. That lets some parallel pipelines locate branch boundaries more efficiently.

However, after operations like `filter`, output counts can no longer be deduced from input counts. A `SIZED` source does not mean **every downstream stage stays `SIZED`**. Flags enable optimizations without altering the contract of `limit(n)` or `skip(n)`.

If the input comes from a database query, loading everything into the JVM and calling `skip` behaves completely differently from **paginating directly at the query layer with proper ordering and indexes**. Choosing where to slice is a data-architecture decision, not just a Stream performance question.

## 5. When Should You Use `unordered()`?

Use `unordered()` only when business rules genuinely allow **any subset**.

For example, suppose you want to **process at most a sample size for exploratory statistics** from a source where order does not matter and uniform random sampling is not required:

~~~java
long selectedCount = IntStream.range(0, 100)
        .parallel()
        .unordered()
        .limit(12)
        .count();
// 12
~~~

Do not assert **the exact first 12 numbers** in this case. Relaxing element choice can reduce coordination overhead, though **it does not promise a speedup** on every source: a `SIZED`/`SUBSIZED` range may already run ordered very fast.

For user-facing pagination or systems needing repeatable output, choose an ordered pipeline and **do not add `unordered` just to boost a benchmark**:

~~~java
List<Integer> page = IntStream.range(0, 50)
        .boxed()
        .skip(10)
        .limit(5)
        .toList();
// [10, 11, 12, 13, 14]
~~~

### 5.1. `unordered` Affects Both `skip` and `limit`

~~~java
IntStream.range(0, 100)
        .parallel()
        .unordered()
        .skip(50)
        .limit(5)
        .toArray();
~~~

The result is a valid 5-element subset, yet **not required** to start at 50. Adding `unordered()` before `skip(50)` means you have abandoned the notion of "skip the first 50 values in ascending sequence."

If you only need any `n` elements, usually call `unordered().limit(n)` directly instead of chaining an unnecessary `skip`. `skip` is only meaningful in business logic when you genuinely want to skip specific leading elements; on an unordered stream, which elements get skipped is undefined with respect to encounter order.

### 5.2. Do Not Use `unordered` to "Fix" Unstable Results

If input order is unstable due to reading from a `Set` or an un-ordered query without `ORDER BY`, `unordered()` does not create repeatable ordering. For stable pages, **establish source order first** with a comparator or a query backed by a guaranteed sort key.

Seeing a `HashSet` happen to return the same order across several runs is not a contract for paginated records. Never write tests based on accidental order assuming it is encounter order.

## 6. When Should You Switch to `sequential()`?

Oracle also notes that if you must **preserve encounter order** and are hitting time/memory bottlenecks with parallel `limit`/`skip`, switching to sequential mode can improve performance.

Example:

~~~java
List<Integer> page = IntStream.range(0, 1_000_000)
        .parallel()
        .sequential()
        .skip(900_000)
        .limit(10)
        .boxed()
        .toList();
~~~

This is runnable Java on JDK 17+. `sequential()` changes the pipeline's execution mode. In Streams, do not rely on placing `parallel()` or `sequential()` mid-pipeline to "pin individual stages" to specific threads; **the pipeline's final mode** governs execution when the terminal operation runs.

Switching to sequential can reduce parallel coordination overhead, though skipping many elements still carries cost if the source lacks random-access optimization. Do not turn this hint into a blanket rule that "sequential is always faster." Benchmark both configurations on identical data and correctness criteria.

If heavy CPU computations remain on many elements, dropping parallelism might increase total runtime. Consider separating **fetching the exact page** from **processing the elements** when the pipeline and data structures allow, while preserving semantics and verifying empirically.

## 7. Ordering With `filter`, `map`, `sorted`, and `distinct`

### 7.1. `filter` Before or After `skip`/`limit`?

Suppose:

~~~text
Source:   [A, B, C, D, E, F]
Remove B: [A, C, D, E, F]
~~~

Call:

~~~java
List<String> result = names.stream()
        .filter(s -> !s.equals("B"))
        .skip(1)
        .limit(2)
        .toList();
// [C, D]
~~~

Here `skip(1)` skips **one element of the filtered Stream** (`A`), not index 1 of the original List (`B`). Putting `skip` before `filter` can change the meaning:

~~~java
List<String> changed = names.stream()
        .skip(1)
        .filter(s -> !s.equals("B"))
        .limit(2)
        .toList();
// [C, D] on this data, yet for a different reason.
~~~

The two examples happen to yield the same output on this chosen dataset. Never conclude `skip` and `filter` are interchangeable in general. Consider a counterexample:

~~~java
List<String> a = Stream.of("A", "B", "C", "D")
        .filter(s -> !s.equals("A"))
        .skip(1)
        .limit(2)
        .toList();
// [C, D]

List<String> b = Stream.of("A", "B", "C", "D")
        .skip(1)
        .filter(s -> !s.equals("A"))
        .limit(2)
        .toList();
// [B, C]
~~~

Filtering first shifts the positions of retained elements; slicing afterward applies **to the intermediate result**. This is the general rule: **`skip`/`limit` operate on positions in the Stream immediately preceding them**, not fixed positions in the original source.

### 7.2. `map` and Slicing

`map` is a per-element transformation that inherently preserves element count when each input produces one output:

~~~java
List<String> lower = names.stream()
        .skip(2)
        .limit(3)
        .map(String::toLowerCase)
        .toList();
// [c, d, e]
~~~

If the mapper is a pure function, slicing before mapping usually avoids transforming unneeded elements; however, **do not treat mapper invocation count as a contract**. Stream implementations may optimize stages or execute in parallel differently than expected.

If the mapper has side effects (sending notifications, incrementing counters, etc.), reordering stages changes those side effects too; however, that is usually a sign to **extract side effects out of the pipeline** instead of mutating state inside mappers.

### 7.3. `sorted` Before `limit`: Top-k vs. Sorting a Prefix

~~~java
List<Integer> smallest = Stream.of(9, 4, 1, 8, 2)
        .sorted()
        .limit(2)
        .toList();
// [1, 2]

List<Integer> sortedPrefix = Stream.of(9, 4, 1, 8, 2)
        .limit(2)
        .sorted()
        .toList();
// [4, 9]
~~~

**The two expressions mean different things.** `sorted().limit(2)` needs the two smallest elements across the entire source, whereas `limit(2).sorted()` only sorts the first two elements of the Stream.

In performance terms, `sorted` is a stateful operation. On an unsorted source, it typically must examine a large amount of data—even the entire source—before emitting elements in order. Do not assume `limit(2)` after `sorted` avoids sorting costs. If you only need top-k from huge data, you may need a specialized heap/index/query algorithm.

### 7.4. `distinct` and Slicing

~~~java
List<String> result = Stream.of("a", "a", "b", "c", "c", "d")
        .distinct()
        .skip(1)
        .limit(2)
        .toList();
// [b, c]
~~~

`distinct` collapses duplicates into unique values. `skip(1)` skips **the first distinct value**, not the first duplicate record in the source. On an ordered Stream, `distinct` is stable in encounter order, retaining the first occurrence of duplicates. On an unordered Stream, there is no guarantee which duplicate is kept.

Combining `distinct`, `sorted`, `skip`, and `limit` on an ordered parallel Stream can increase state/buffering costs. Do not call `unordered()` merely because a pipeline is long: drop ordering only when semantics genuinely allow it.

## 8. Pagination With `skip(offset).limit(size)`

Simple pattern:

~~~java
List<T> page = source.stream()
        .skip(offset)
        .limit(pageSize)
        .toList();
~~~

This is a **general pattern** where `source` is a collection with stable order, `offset` is `long >= 0`, and `pageSize` is `long >= 0`. `toList()` requires JDK 16+; for Java 8 projects, use `collect(Collectors.toList())`.

If pages are 0-indexed:

\[
\text{offset} = \text{pageIndex} \times \text{pageSize}
\]

Example:

~~~java
int pageIndex = 2; // Third page when counting from 0.
int pageSize = 3;

long offset = Math.multiplyExact((long) pageIndex, pageSize);

List<Integer> page = IntStream.range(0, 12)
        .boxed()
        .skip(offset)
        .limit(pageSize)
        .toList();
// [6, 7, 8]
~~~

### 8.1. Why Cast Before Multiplying?

Wrong:

~~~java
long offset = pageIndex * pageSize;
~~~

If both operands are `int`, multiplication runs **in `int` first**, possibly overflowing, and only then widens the wrong result to `long`.

Correct:

~~~java
long offset = Math.multiplyExact((long) pageIndex, pageSize);
~~~

At least one operand is widened to `long` **before multiplication**; `Math.multiplyExact` also detects `long` overflow instead of producing a corrupted offset. Also validate `pageIndex >= 0` and `pageSize >= 0` per the input contract before computing; if multiplication overflows, the API should reject the request or cap query limits appropriately.

### 8.2. Pagination Requires a Stable Order

When displaying lists to users, "page 2" only makes sense when **a deterministic order exists**. If the source is an unordered set or a database query without `ORDER BY`, positional `skip` can return unstable elements across calls.

Specify a primary ascending/descending sort key and a **stable tie-breaker** when records can share the primary value, for example:

~~~java
Comparator<Order> byTimeThenId =
        Comparator.comparing(Order::createdAt)
                .thenComparing(Order::id);
~~~

This is an **illustrative snippet** using getters and an application-defined `Order` class. Sorting only by `createdAt` when multiple records share a timestamp can make their relative order depend on input order, causing duplicates or skipped items across pages; adding a unique ID produces a total order.

### 8.3. Offset Pagination Over Changing Data

Even with stable sorting, two calls fetching consecutive pages can read **two different source snapshots**:

- New records inserted before the current position can push a record onto the next page as a duplicate.
- Deleted records can cause a record to be skipped across page boundaries.
- Updating a sort key can shift an element across page boundaries.

This is a **data consistency and read-isolation** issue, not something `skip`/`limit` solves. If consistent paging during a viewing session is required, use snapshots, data versioning, or cursor/keyset pagination at the storage layer.

### 8.4. Do Not Make the JVM Process Entire Queries Just to `skip`

If data resides in a database or search engine, consider **paginating at the source**:

~~~sql
SELECT id, created_at, title
FROM items
ORDER BY created_at ASC, id ASC
LIMIT 20 OFFSET 100;
~~~

This is **illustrative SQL**; exact syntax and performance vary by database engine. For deep offsets, databases may still scan many rows before returning the page. With proper indexes and ordering, a query avoids transferring thousands or millions of rows to the JVM; for deep paging over frequently changing data, consider keyset pagination instead of offset.

The key point is **slicing at the right layer for the source**. `Stream.skip` operates on a Stream, not as a database API, and does not push `OFFSET` down into queries automatically.

## 9. Infinite Streams: `limit` Is Essential for Termination

A Stream can generate infinitely many elements:

~~~java
Stream<Integer> numbers = Stream.iterate(0, n -> n + 1);
~~~

The two-argument `Stream.iterate` creates an **ordered Stream**. Collecting an entire infinite Stream without a stopping condition prevents terminal operations like `toList` from terminating normally because the data never ends. Using `limit` yields a finite slice:

~~~java
List<Integer> firstFive = Stream.iterate(0, n -> n + 1)
        .limit(5)
        .toList();
// [0, 1, 2, 3, 4]
~~~

Combined with `skip`:

~~~java
List<Integer> fromFive = Stream.iterate(0, n -> n + 1)
        .skip(5)
        .limit(3)
        .toList();
// [5, 6, 7]
~~~

`skip(5)` **does not turn an infinite source finite**. The trailing `limit(3)` bounds the output. Calling `skip` followed by `toList()` on an infinite Stream without a limit or termination condition never terminates normally.

### 9.1. `limit` Is Necessary, Yet Not Always Sufficient

The Java Stream package documentation states that **the presence of a short-circuiting operation is necessary, yet not sufficient**, to guarantee termination of every infinite pipeline. Example:

~~~java
Stream.iterate(0, n -> n + 1)
        .filter(n -> n < 0)
        .limit(5)
        .toList();
~~~

This is a **counterexample not meant to be run**: the source continuously generates non-negative numbers (until `int` arithmetic wraps around if run long enough), so the filter initially emits nothing; waiting for 5 matching elements will not terminate as expected. To avoid relying on overflow and give a truly non-terminating counterexample, consider:

~~~java
Stream.generate(() -> 1)
        .filter(x -> x == 2)
        .limit(5)
        .toList(); // Does not terminate normally.
~~~

The infinite source emits only `1`, so `filter` passes nothing; `limit` never receives enough elements and the terminal cannot finish. Do not run this snippet in the main demo program.

### 9.2. Huge `skip` on Element-by-Element Generators

~~~java
Stream.iterate(0L, n -> n + 1L)
        .skip(1_000_000L)
        .limit(10)
        .toList();
~~~

This snippet is only for cost analysis; there is no need to run it to understand it. `iterate` computes elements sequentially, so skipping a huge count wastes CPU/time compared to starting directly at the target index.

For sequence values computable by formula, `LongStream.range(1_000_000, 1_000_010)` expresses "just that range" much more clearly. Do not assume all other Stream sources support indexed access: many sources (iterators, files, network streams) are one-way and must traverse elements to skip them.

## 10. `limit` and `skip` on Primitive Streams

All three primitive streams provide both APIs:

~~~java
IntStream.range(0, 10).skip(3).limit(2);   // IntStream.
LongStream.range(0L, 10L).skip(3).limit(2); // LongStream.
DoubleStream.of(1.0, 2.0, 3.0).limit(2);   // DoubleStream.
~~~

These lines are **pipeline fragments**, without a terminal operation. `skip`/`limit` always accept a non-negative `long`, even on `IntStream`. `boxed()` is unnecessary when only calling `sum()`, `average()`, or `toArray()` on primitives; `boxed()` is needed only when downstream APIs require objects, such as `List<Integer>`.

~~~java
int[] result = IntStream.range(0, 10)
        .skip(3)
        .limit(4)
        .toArray();
// [3, 4, 5, 6]
~~~

Results and encounter-order rules match object Stream semantics. Performance contracts in ordered parallel pipelines are identical; primitives grant no exemption.

### 10.1. Do Not Confuse `limit` With Byte Limits or Timeouts

`limit(n)` counts **Stream elements**, not bytes, nested records inside an element, or milliseconds elapsed. If each element is a chunk containing multiple records, `limit(5)` keeps 5 chunks, not 5 inner records.

If your goal is a deadline, timeout, or memory budget, use dedicated mechanisms (backpressure, cancellation, batching, deadline checks, etc.) tailored to the source and system. `limit` does not guarantee stopping within `x` milliseconds.

## 11. Terminal Operations Can Affect Execution

A pipeline executes only when a terminal operation runs, and **terminal operations may optimize** using source/pipeline metadata. This matters particularly if you try to use `peek` for observation.

Example:

~~~java
long count = List.of("A", "B", "C", "D").stream()
        .peek(System.out::println)
        .limit(2)
        .count();
// count equals 2; there is no guarantee of exactly 2 println lines.
~~~

This code compiles and runs, yet **should not be used to verify processing counts**. Per Stream API notes, if the implementation can determine `count()` from source size and size-preserving stages, it may omit `peek`/`map` callbacks without altering the result.

Likewise, in parallel Streams, timing and threads executing callbacks can differ from encounter order. **Do not build business logic around how many callbacks are skipped or extra-executed** by `limit`/`skip`.

To verify behavior, produce results with terminals like `toList()`/`toArray()` or assert values against an independent oracle. If mandatory side effects are required, place them in explicit processing APIs with controlled sources and threading, rather than relying on `peek` when `limit`/`skip` slice the pipeline.

## 12. Complete Java Program: `limit`, `skip`, Ordered, and Unordered

Save the program as **`StreamSliceDemo.java`**. It runs on **JDK 17+**; `Stream.limit`, `skip`, `unordered`, and `parallel` have existed since Java 8. The code uses `List.of` (Java 9+) and `Stream.toList` (Java 16+), both current APIs consistent with using still-applicable knowledge.

The program selects tests with **deterministic outputs**:

- Slicing on an ordered `List`.
- Comparing stage order between `limit` and `skip`.
- `filter`, `map`, `sorted`, and `distinct` before slicing.
- Ordered parallel Stream preserving exact positions.
- Unordered parallel Stream **checking only the count**, without assuming specific elements chosen.
- Infinite Streams with `limit` and `skip + limit`.
- Boundary value `0`, skipping past length, and negative arguments.
- Pagination with overflow-checked offset multiplication.

~~~java
import java.util.*;
import java.util.stream.*;

public class StreamSliceDemo {
    public static void main(String[] args) {
        List<String> names = List.of("A", "B", "C", "D", "E", "F");

        System.out.println("limit 3: "
                + names.stream().limit(3).toList());
        System.out.println("skip 2: "
                + names.stream().skip(2).toList());
        System.out.println("page: "
                + names.stream().skip(2).limit(3).toList());
        System.out.println("reverse order: "
                + names.stream().limit(3).skip(2).toList());

        System.out.println("filtered slice: "
                + names.stream().filter(s -> !s.equals("B"))
                        .skip(1).limit(2).toList());
        System.out.println("mapped slice: "
                + names.stream().skip(2).limit(3)
                        .map(String::toLowerCase).toList());
        System.out.println("sorted slice: "
                + Stream.of(9, 4, 1, 8, 2).sorted()
                        .skip(1).limit(2).toList());
        System.out.println("distinct slice: "
                + Stream.of("a", "a", "b", "c", "c", "d")
                        .distinct().skip(1).limit(2).toList());

        System.out.println("ordered parallel: "
                + IntStream.range(0, 20).parallel()
                        .skip(7).limit(5).boxed().toList());
        System.out.println("unordered limit count: "
                + IntStream.range(0, 100).parallel()
                        .unordered().limit(7).count());
        System.out.println("unordered skip+limit count: "
                + IntStream.range(0, 100).parallel()
                        .unordered().skip(90).limit(3).count());

        System.out.println("infinite limit: "
                + Stream.iterate(0, n -> n + 1)
                        .limit(5).toList());
        System.out.println("infinite slice: "
                + Stream.iterate(0, n -> n + 1)
                        .skip(5).limit(3).toList());
        System.out.println("skip past end: "
                + names.stream().skip(99).toList());
        System.out.println("limit zero: "
                + names.stream().limit(0).toList());

        int pageIndex = 2;
        int pageSize = 3;
        long offset = Math.multiplyExact((long) pageIndex, pageSize);
        System.out.println("numeric page: "
                + IntStream.range(0, 12).boxed()
                        .skip(offset).limit(pageSize).toList());

        try {
            names.stream().limit(-1);
        } catch (IllegalArgumentException expected) {
            System.out.println("Negative limit rejected");
        }
        try {
            names.stream().skip(-1);
        } catch (IllegalArgumentException expected) {
            System.out.println("Negative skip rejected");
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamSliceDemo.java
java StreamSliceDemo
~~~

Stdout:

~~~text
limit 3: [A, B, C]
skip 2: [C, D, E, F]
page: [C, D, E]
reverse order: [C]
filtered slice: [C, D]
mapped slice: [c, d, e]
sorted slice: [2, 4]
distinct slice: [b, c]
ordered parallel: [7, 8, 9, 10, 11]
unordered limit count: 7
unordered skip+limit count: 3
infinite limit: [0, 1, 2, 3, 4]
infinite slice: [5, 6, 7]
skip past end: []
limit zero: []
numeric page: [6, 7, 8]
Negative limit rejected
Negative skip rejected
~~~

### 12.1. Reading the Output Semantically

1. `limit 3: [A,B,C]` and `skip 2: [C,D,E,F]` confirm both operations independently on an ordered List.
2. `page: [C,D,E]` differs from `reverse order: [C]`, illustrating that intermediate operation order is part of semantics.
3. `filtered slice: [C,D]` and `mapped slice: [c,d,e]` show slicing applies to positions at the **current stage**.
4. `sorted slice: [2,4]` and `distinct slice: [b,c]` show sorting or deduplicating before slicing changes the candidate sequence.
5. `ordered parallel: [7,8,9,10,11]` confirms parallelism **does not erase encounter order**.
6. `unordered limit count: 7` and `unordered skip+limit count: 3` check only counts. **Do not infer an exact value set** because the pipeline removed ordering requirements.
7. `infinite limit` and `infinite slice` terminate because `limit` caps output after finitely many steps satisfying the condition.
8. `skip past end: []` and `limit zero: []` are valid edge cases.
9. `numeric page: [6,7,8]` computes offset from page index and page size.
10. Calls with negative arguments are rejected with `IllegalArgumentException`; these input errors occur when constructing the corresponding pipeline stage, before consuming results.

**Do not design tests relying on how many times `map`, `filter`, or `peek` callbacks run when the framework executes in parallel or optimizes the pipeline.** The program asserts only outputs guaranteed by the API contract.

## 13. Testing Encounter Order and Counts Properly

A good test suite must distinguish **deterministic results of ordered Streams** from **invariants when Streams are unordered**.

| Test Case | Primary Expectation |
|---|---|
| Ordered List + `limit(3)` | Exact first three elements in List order |
| Ordered List + `skip(2)` | Skips exact first two elements |
| `skip(2).limit(3)` | Retains indices 2..4 if enough data exists |
| `limit(3).skip(2)` | Retains at most one element from the three-element prefix |
| `limit(0)` | Empty result |
| `skip(0)` | Unchanged result |
| `skip(n)` with `n` > size | Empty result |
| `limit(-1)` or `skip(-1)` | Throws `IllegalArgumentException` |
| Ordered parallel | Value set and ordering match ordered semantics |
| Unordered parallel + `limit` | Exact count and subset of source; do not assert "first n elements" |
| Unordered parallel + `skip` | Retains semantic count; do not assert which specific IDs were skipped |
| `filter` before slicing | Positions computed over the filtered sequence |
| `sorted` before slicing | Output follows sorted order, not original order |
| Infinite Stream + `limit` | Terminates if pipeline yields enough elements for the limit |
| Infinite Stream + never-matching `filter` | May not terminate despite trailing `limit` |
| Pagination over mutating source | Test snapshot/tie-breaker behavior, not just `skip`/`limit` |

### 13.1. Test Oracle Using `List.subList`

For an ordered `List<T>`, expected output can be computed by index:

~~~java
List<Integer> source = List.of(4, 8, 15, 16, 23, 42);

int from = 2;
int max = 3;
int to = Math.min(source.size(), from + max);

List<Integer> expected = source.subList(from, to);
List<Integer> actual = source.stream()
        .skip(from)
        .limit(max)
        .toList();

if (!expected.equals(actual)) {
    throw new AssertionError("Ordered slice mismatch");
}
~~~

This Java 17+ snippet runs with `import java.util.*;`. In production code with untrusted `from`/`max`, **validate non-negativity and guard against overflow** before adding, as in the pagination section. Here the small values are known safe.

Compare Lists by value and position when the source is ordered. Never force a `subList` expectation onto an unordered Stream: that violates the contract.

### 13.2. Testing Invariants When Unordered

If a finite source has 100 distinct elements and calls `unordered().limit(7)`, you can assert:

- The count is exactly 7 when the source has at least 7 elements.
- Resulting elements all belong to the source set.
- No new values were invented by `limit`.
- If the source had no duplicates, `limit` did not introduce duplicates.

**Do not assert** that the output must be `[0,1,2,3,4,5,6]` or stay identical across JDKs/CPUs. An implementation might happen to return that list, yet it is not a portable guarantee.

### 13.3. Keep Performance Tests Separate From Correctness Tests

Benchmarks should measure appropriate alternatives:

1. Sequential ordered `skip`/`limit`.
2. Parallel ordered `skip`/`limit`.
3. Parallel unordered `skip`/`limit` **only when semantics permit**.
4. Direct slicing on random-access sources or source-level paginated queries.

Use identical data, JIT warmup, avoid side effects distorting measurements, measure time/memory, and repeat sufficiently. In Java, JMH is far better than a single `System.nanoTime()` call. Verify **correctness first**, then optimize runtime.

Do not benchmark an unordered version producing a different result set than an ordered problem and conclude "it's faster so we can swap it in." Two such programs have **different output contracts**.

## 14. Common Mistakes

**Mistake 1 — Thinking `limit(n)` always processes only `n` source elements.** `filter` can drop many elements, `sorted` may inspect a large source, and parallel execution can process branches concurrently; `limit` only guarantees at most `n` outputs.

**Mistake 2 — Calling `skip(n)` short-circuiting.** `skip` is stateful, yet not short-circuiting like `limit`; it discards a prefix and lets the rest flow through.

**Mistake 3 — Swapping `skip` and `limit`.** `skip(2).limit(3)` differs from `limit(3).skip(2)`; swapping them "for readability" drops elements.

**Mistake 4 — Swapping `filter` and `skip` thinking the result stays the same.** Positions after `filter` are counted on the filtered sequence, not original indices; verify against business rules.

**Mistake 5 — Using `unordered()` to optimize ordered pagination.** Dropping encounter order means skipped/limited elements can be arbitrary; pagination loses the meaning of "next page."

**Mistake 6 — Thinking `parallel` automatically drops order.** `list.parallelStream()` still preserves encounter order; `limit` and `skip` must obey that order.

**Mistake 7 — Treating `unordered` as shuffle/random sampling.** It only drops ordering constraints; it provides neither random distribution nor reproducibility.

**Mistake 8 — Relying on log order in `peek`/`map`.** Callbacks may execute on multiple threads and stages may be optimized away; never put critical business logic into side effects.

**Mistake 9 — Paginating without a tie-breaker.** If order is not total or data changes between reads, records can repeat or disappear across pages. Use stable sort keys and consistency policies.

**Mistake 10 — Offset multiplication overflow.** `long offset = intPage * intSize` can overflow `int` before widening; cast early and use `Math.multiplyExact` with input validation.

**Mistake 11 — Discarding huge volumes in the JVM when the source supports paged queries.** `skip` does not automatically become SQL `OFFSET`; consider pushing slicing down to the DB or structured source.

**Mistake 12 — Calling `limit` on an infinite Stream and assuming it always terminates.** If a `filter` passes no elements, the pipeline never reaches its stop condition despite `limit`.

**Mistake 13 — Reusing the same Stream after a terminal operation.** Streams are single-use; create a fresh Stream from the source for each query.

**Mistake 14 — Assuming `sorted().limit(k)` equals `limit(k).sorted()`.** The first finds the `k` smallest elements across the whole source; the second sorts only the first `k` input elements.

**Mistake 15 — Treating `sequential()` as a per-stage command.** Sequential/parallel mode applies to the whole pipeline when executed, not as a schedule contract for individual callbacks.

## 15. Self-Practice Exercises

1. Given an ordered Stream `[10,20,30,40,50,60]`, predict `skip(2).limit(3)` and `limit(3).skip(2)`.
2. Why must `IntStream.range(0,100).parallel().limit(5)` return `0..4`, whereas adding `unordered()` removes that requirement?
3. A source has 10 million records, and you need 20 records after the first 8 million. What factors determine whether `skip(8_000_000).limit(20)` is expensive?
4. A website uses `HashSet.stream().skip(20).limit(10)` to render page 3. What issue can occur?
5. Use `filter` to select active records and then `skip`/`limit`. Should offsets be interpreted against the original list or against active records?
6. When is `limit(5)` insufficient to terminate an infinite Stream?
7. Why does `Stream.of(9,4,1,8,2).sorted().limit(2)` differ from `limit(2).sorted()`?
8. Write a safe offset formula for 0-based pages given two non-negative `int` variables.
9. How does `Stream.generate(...)` differ from `Stream.iterate(...)` in encounter order?
10. Why should you assert output data instead of counting invocations inside `peek`?
11. An application only needs any 100 elements from a large dataset. Can `unordered().limit(100)` be considered? Is it a uniform random sample?
12. If a database already supports `ORDER BY` + pagination, why is slicing at the DB sometimes better than loading everything into the JVM?
13. Data changes while a user navigates between two pages. Why can't `skip + limit` alone prevent duplicates or missed records?
14. Given an ordered `List`, write a test oracle checking `skip(from).limit(size)` using `subList` indices.

**Suggested answers:**

1. `[30,40,50]` and `[30]`.
2. Because the range's encounter order is preserved in parallel; `unordered` removes the constraint of taking the exact leading prefix.
3. Whether the source supports splitting/`SIZED` or random access, whether `filter`/`sort` appear in the pipeline, parallel/ordered mode, upstream costs, and memory/buffering.
4. `HashSet` does not guarantee encounter order, so pages can be unstable; define a sort with a tie-breaker if repeatable pagination is needed.
5. With `filter` before `skip`, the offset counts **filtered** records; original indices do not apply automatically.
6. When upstream stages fail to produce enough elements (e.g., a filter rejects everything) or processing blocks.
7. One sorts the whole source to pick the two smallest; the other sorts only the initial two elements.
8. `long offset = Math.multiplyExact((long) pageIndex, pageSize);` after validating non-negativity.
9. `iterate` has sequential encounter order; `generate` produces an unordered infinite source.
10. Streams can optimize stages or execute across threads; invocation count/order is not part of the slicing contract.
11. Yes if order is unneeded, yet it **must not** be treated as random sampling with guaranteed distribution.
12. To reduce network transfer and leverage source-side filtering, indexes, and ordering, though deep offsets can still be costly.
13. Insertions, deletions, or sort-key updates shift boundaries; snapshots, cursors, or another consistency model are needed.
14. Compute valid bounds from `from` and `from + size` after validation, then compare the result List with `subList`.

## Takeaways

- `limit(n)` keeps at most `n` elements; **short-circuiting stateful**.
- `skip(n)` discards the first `n` elements; **stateful, yet not short-circuiting**. Both require non-negative `n`.
- With **encounter order**, the exact leading prefix is selected/skipped. Parallelism does not remove order, so ordered parallel slicing can cost coordination and memory.
- `unordered()` can reduce cost when **order genuinely does not matter**, yet changes semantics; do not use it for stable pagination or as a replacement for sampling algorithms.
- `sequential()` is sometimes faster than parallel when order must be preserved; measure performance on real data and environments.
- Positions of `filter`, `sorted`, `distinct`, `skip`, and `limit` in a pipeline **carry meaning** and must not be swapped arbitrarily.
- Pagination needs input validation, overflow-safe offsets, stable sorting, and a policy for mutating data.
- On infinite Streams, `limit` enables termination, yet is insufficient if upstream stages never pass elements through.
- Assert **output values** per the API contract; do not assert invocation counts or exact execution threads of `map`, `filter`, or `peek`.

### Supported Official Documentation

- [Oracle Java SE 26 — `Stream.limit`/`skip`, API Note on ordered parallel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — `java.util.stream`: Ordering, short-circuiting, side effects](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 26 — `BaseStream.unordered`/`sequential`/`parallel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html)
- [Oracle Java SE 26 — `IntStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle Java SE 26 — `LongStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html)
- [Oracle Java SE 26 — `DoubleStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html)
- [Oracle Java SE 26 — `Spliterator.SIZED`/`SUBSIZED`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html)

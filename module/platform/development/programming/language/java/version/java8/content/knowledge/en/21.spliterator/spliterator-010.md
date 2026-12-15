# StreamSupport and Testing Parallel Stream Sources (Java 8+)

When a data structure does not expose a built-in `stream()` method or you need to build a custom stream source, Java provides the **`StreamSupport`** utility class. It turns a **`Spliterator`** into a `Stream<T>`, `IntStream`, `LongStream`, or `DoubleStream`, while allowing you to choose sequential or parallel mode.

The hard part is not passing `parallel = true`, but fulfilling the **data source contract**: does `trySplit()` partition elements accurately, do branches duplicate or drop items, is order preserved under `ORDERED`, does `estimateSize()` match `SIZED/SUBSIZED`, and is data protected from out-of-contract mutation while a terminal operation runs?

This lesson shows how to use `StreamSupport`, design an evenly splittable `Spliterator.OfInt`, **test source correctness in both modes**, and recognize limits to understand before optimizing performance. The APIs used in the examples have existed since Java 8 and remain supported in modern JDKs; programs are Java 17+ compatible.

## 1. When do you actually need `StreamSupport`?

For standard lists or sets, the obvious choice is usually:

```java
List<String> names = Arrays.asList("Lan", "An", "Binh");
Stream<String> sequential = names.stream();
Stream<String> parallel = names.parallelStream();
```

This is an illustrative example with `import java.util.*;` and `import java.util.stream.*;`.

For a `Collection`, you normally **do not need to call `StreamSupport` manually** because `stream()` / `parallelStream()` already uses the collection's `Spliterator`. `StreamSupport` is more useful when:

- Writing a **custom collection type or data source** that wants to expose a stream without implementing the full `Collection` interface.
- You already have a `Spliterator<T>` (or `Spliterator.OfInt/OfLong/OfDouble`) and want to turn it into a Stream API pipeline.
- You want explicit control over **creating the spliterator when the terminal operation starts** via the `Supplier` overload.
- You need to test a custom spliterator in both sequential and parallel modes to catch bugs in `trySplit`, sizing, ordering, or characteristic flags.

Note: `StreamSupport` is a low-level API, mostly intended for **library and data structure authors**. For a contiguous numeric range, `IntStream.range(...)` is usually easier to understand than a custom Spliterator. Custom Spliterators should only be used when the source genuinely has specialized properties or traversal semantics.

## 2. Two stream-creation overloads and the meaning of `parallel`

For reference streams, the two main forms are:

```java
Stream<T> stream = StreamSupport.stream(spliterator, parallel);

Stream<T> delayed = StreamSupport.stream(
    supplier, characteristics, parallel);
```

These are **illustrative signatures**, where variables must be declared with appropriate types.

| API | How the source is supplied | When to consider |
| --- | --- | --- |
| `stream(Spliterator<T>, boolean)` | Already have a spliterator at stream creation time | Immutable, concurrent, or **late-binding** spliterators |
| `stream(Supplier<? extends Spliterator<T>>, int, boolean)` | Have a spliterator factory; supplier is invoked lazily | Want to shrink the interference window on mutable sources |
| `intStream(Spliterator.OfInt, boolean)` | Specialized source for `int` | Avoid boxing every element |
| `intStream(Supplier<? extends Spliterator.OfInt>, int, boolean)` | Supplier creating an `int` source lazily | Need late construction for primitive sources |
| `longStream(...)` / `doubleStream(...)` | Specialized versions for `long`/`double` | Sources storing long integers or floating-point values |

Both `stream` overloads and the primitive versions remain supported APIs. The boolean flag:

- `false`: stream is created in **sequential** mode.
- `true`: stream is created in **parallel** mode.

You can check with `isParallel()` or switch via `parallel()` / `sequential()`. However, **`isParallel() == true` does not prove multiple threads actually processed elements**; it merely indicates the pipeline's mode. The runtime may run fewer tasks when the source is small, `trySplit()` fails to split, or work is not worth splitting.

`Spliterator` is used by a stream under **single-use consumption**. To compare `sequential` vs. `parallel`, create **two fresh spliterators/streams**, never reuse the same traversed instance.

### What does the `Supplier` overload actually defer?

```java
int[] limit = {3};

IntStream direct = StreamSupport.intStream(
    new RangeSpliterator(0, limit[0]), false);

IntStream deferred = StreamSupport.intStream(
    () -> new RangeSpliterator(0, limit[0]),
    RangeSpliterator.FLAGS,
    false);

limit[0] = 5;
```

`RangeSpliterator` is fully defined in section 8. By the time the terminal operation runs:

- `direct.toArray()` produces `[0, 1, 2]` because **`RangeSpliterator`'s constructor itself** fixed `fence = 3` at creation time. That **does not mean every directly passed spliterator snapshots early**: another late-binding spliterator can still pick up valid pre-traversal edits.
- `deferred.toArray()` produces `[0, 1, 2, 3, 4]`: the supplier creates a fresh spliterator **after the terminal operation starts**, when `limit[0]` is already 5.

Per the `StreamSupport` contract, `Supplier.get()` is invoked **at most once** and only after the terminal operation starts. The `characteristics` value passed into this overload **must exactly equal** `supplier.get().characteristics()`; otherwise, the API warns of undefined behavior.

A Supplier helps **narrow the time window** during which a source is vulnerable before the terminal operation runs; it **does not automatically make a mutable collection thread-safe** and does not permit arbitrary source mutation while the pipeline executes.

## 3. Core contract of `Spliterator`

`Spliterator<T>` knows both how to **traverse elements** and how to **split the remainder** into independent branches to support parallel processing.

| Method | Meaning | Key check |
| --- | --- | --- |
| `tryAdvance(Consumer)` or `tryAdvance(IntConsumer)` | Consumes at most one element, returning `true` if one existed | No duplicates, stays within bounds, returns `false` when exhausted |
| `forEachRemaining(...)` | Traverses remaining elements | Emits exact remaining elements, no extras or omissions |
| `trySplit()` | Returns a spliterator holding **part** of the unconsumed elements; original spliterator keeps the rest | Disjoint parts whose union equals unconsumed source |
| `estimateSize()` | Estimates remaining element count | Non-negative, consistent with `SIZED` and post-split state |
| `characteristics()` | Properties **committed to** by the spliterator | Enable only flags true of data and all methods |
| `getExactSizeIfKnown()` | Exact size when `SIZED` is present, otherwise `-1` | Holds exact value if source commits to `SIZED` |

### Key characteristic flags

| Flag | Commitment | Common mistake |
| --- | --- | --- |
| `ORDERED` | Has encounter order; on split, returned spliterator must be a **strict prefix** of remaining elements | Interleaved split branches while still setting `ORDERED` |
| `SIZED` | `estimateSize()` reflects exact size under API-specified conditions | Returning `Long.MAX_VALUE` or rough guesses while setting `SIZED` |
| `SUBSIZED` | Every child spliterator created by `trySplit()` also has `SIZED` and `SUBSIZED` | Declaring `SUBSIZED` without knowing child branch sizes |
| `IMMUTABLE` | Source cannot be structurally modified during traversal | Setting it on a source undergoing arbitrary `add/remove` |
| `CONCURRENT` | Source permits concurrent structural edits with a documented consistency policy | Thinking using `parallelStream` lets you turn on `CONCURRENT` |
| `NONNULL` | Every supplied element is non-`null` | Object source that may contain `null` |
| `DISTINCT` | No pair of elements is equal under `equals` | Data containing duplicates |
| `SORTED` | Encounter order obeys natural order or a `Comparator` | Setting `SORTED` without guaranteeing order |

`Spliterator.CONCURRENT` describes a **source structure that can be modified concurrently per source contract**, **not** `Collector.Characteristics.CONCURRENT` and **not** a prerequisite to run a stream in parallel.

A spliterator must generally **not be assumed thread-safe for multiple threads concurrently calling `tryAdvance()` or `trySplit()` on the same instance**. Instead, the framework can split into distinct spliterators and hand each chunk to its own task (serial thread confinement).

### Exact sizes when splitting

For a spliterator with `SIZED | SUBSIZED` not yet traversed, when calling:

```java
long before = source.estimateSize();
Spliterator.OfInt prefix = source.trySplit();

if (prefix != null) {
    long after = prefix.estimateSize() + source.estimateSize();
    // With SUBSIZED under the above conditions, before == after.
}
```

This illustrative snippet assumes `source` is a `Spliterator.OfInt` and all size additions remain within valid `long` range.

`SUBSIZED` requires child spliterators to also have exact sizes. For some tree structures or unbalanced datasets, a source may know its total `SIZED` count without knowing exact branch sizes; **never enable `SUBSIZED` unless genuinely satisfied**.

## 4. `trySplit()` determines useful parallelism

When calling `trySplit()` on a non-exhausted spliterator:

- It may return `null` when splitting is impossible or unwarranted. **Not every** spliterator is required to split.
- If it returns a child spliterator, **the child's elements must be excluded from the parent's remainder**; the two branches must never share elements.
- With `ORDERED`, the returned branch must be a **prefix** of untraversed elements. Thus full order can be recovered by traversing the child branch before the parent's remainder.
- For finite sources, repeated splitting must eventually stop. An algorithm returning non-shrinking branches can loop infinitely or waste tasks.
- Balanced splitting (often near half) gives tasks a fair chance at similar workloads, though performance still depends on branch creation cost and per-element computation weight.

Example for untraversed integer sequence `[0, 1, 2, 3, 4, 5, 6, 7]`:

```text
before split:        [0,1,2,3,4,5,6,7]   estimateSize = 8
                               |
                 trySplit():   |
                /              \
returned prefix: [0,1,2,3]  remaining: [4,5,6,7]
     size 4                             size 4

Two halves do not overlap; prefix first + remaining = original source.
```

What needs testing is the **correctness of splitting**, not merely `trySplit() != null`. A spliterator can return a child branch yet still be broken by dropping elements, duplicating values, or inverting order.

## 5. Designing a primitive `RangeSpliterator` source

The complete example below models the half-open integer interval **`[startInclusive, endExclusive)`** with `startInclusive >= 0`. This is a finite source, immutable after construction, with exact sizing and ascending encounter order.

Properties:

- `index`: next unconsumed element.
- `fence`: exclusive upper bound, fixed after constructor.
- `tryAdvance`: emits `index` then increments by 1; returns `false` when `index == fence`.
- `trySplit`: splits the remainder in half; returns a branch with the smaller elements and shifts the parent's `index` to the midpoint.
- `estimateSize`: `fence - index`, always non-negative due to input validation.
- `FLAGS`: `ORDERED | SIZED | SUBSIZED | IMMUTABLE | NONNULL`. These are all genuine commitments of an immutable half-open integer interval source.

`DISTINCT` could also apply since values are unique, though the example omits non-essential flags. **Do not casually add `SORTED`**: doing so also requires upholding the `getComparator()` contract alongside ascending order; the example intentionally keeps a minimal, easily verified flag set.

### Important design notes

`index + (fence - index) / 2` computes the midpoint from the example's two valid bounds. The constructor restricts the domain to `0 <= startInclusive <= endExclusive`. If designing an `int` range spanning extreme negative/positive values or differences exceeding `int` range, use `long` arithmetic or overflow-safe midpoint math accordingly. Never widen the code to another range while ignoring declared bounds.

`Objects.requireNonNull(action)` enforces the non-null consumer contract. When the action throws an exception, it must propagate; never swallow errors silently or re-emit already consumed elements.

## 6. Testing the source: correctness comes first

A useful test suite checks **two layers**.

### Layer A — unit-testing the spliterator directly

1. **Empty source:** `tryAdvance` returns `false`, `estimateSize()==0`, `trySplit()==null`.
2. **Single element:** emitted once and splitting is not required; e.g., `RangeSpliterator` returns `null`.
3. **Even/odd, non-power-of-two sizes:** split branches still cover all data without duplicates or omissions.
4. **Recursive splitting:** traverse prefix before suffix, verify the list equals the reference sequence.
5. **`SIZED/SUBSIZED`:** pre-split size equals the sum of both branches' sizes (before traversal); after each single-element `tryAdvance`, `estimateSize` decreases accordingly.
6. **Characteristic flags:** `hasCharacteristics(FLAGS)` holds; never report `CONCURRENT` unless the source has a concurrent structural modification policy.
7. **No infinite splitting:** positive half-open intervals shrink steadily; tests cover sizes 0, 1, 2, 3, 17, and 10,000.

### Layer B — testing through `StreamSupport`

Create **a fresh spliterator each time** and compare:

```java
int[] expected = IntStream.range(0, size).toArray();

int[] sequential = StreamSupport.intStream(
    new RangeSpliterator(0, size), false).toArray();

int[] parallel = StreamSupport.intStream(
    new RangeSpliterator(0, size), true).toArray();

if (!Arrays.equals(expected, sequential)
        || !Arrays.equals(expected, parallel)) {
    throw new AssertionError("Mismatch at size " + size);
}
```

The snippet above is extracted from the full program in section 8. `toArray()` is an explicit terminal operation: it forces actual emission of source values and enables element-by-element comparison. Because the spliterator declares `ORDERED`, `toArray()` returns results in encounter order even when the pipeline runs in parallel.

**Do not check only `count()`:** for `SIZED` sources, the Stream API can optimize counting without traversing every element, so a broken `tryAdvance` could slip past tests that only call `count()`. Also **never use `peek()` invocation counts as a correctness check**, since pipelines may skip stages that cannot affect the terminal result.

### Why not assert thread counts?

Counting thread names from `peek()`/`forEach()` varies across machines, data sizes, runtimes, and optimizations. Parallel mode does not guarantee using at least two threads in every run. Functional tests should assert **contracted values and ordering**, never “must use 4 threads” or “parallel is always faster”.

If parallel scalability needs evaluation, write a **dedicated benchmark** with sufficiently large data, heavy work, and reproducible measurement (e.g., JMH). Benchmarks never replace data correctness tests.

## 7. Additional test cases when extending custom sources

| Aspect | Test idea | Why it matters |
| --- | --- | --- |
| Sizes and boundaries | 0, 1, 2, 3, 17, very large, near domain limits | Off-by-one and skewed-split bugs surface at boundaries |
| Duplicates / omissions | Compare `toArray()` against reference; if unordered, compare multiset/frequencies | Sums fail to catch simultaneous drop + duplicate |
| `ORDERED` | Compare array **element by position** against reference | A `sum()` misses swapped order |
| Unordered | Compare multiset or frequency map, do not enforce order | Valid unordered sources are not bugs |
| Manual splits | Split recursively then traverse prefix before suffix | Catches `trySplit()` bugs that parallel runtime might not trigger on small tests |
| `SIZED/SUBSIZED` | Check `getExactSizeIfKnown()`, sum sizes after splits | Wrong declarations mislead stream optimizations |
| Supplier | Mutate data **before** terminal op, verify supplier builds fresh source | Verifies late construction and accurate characteristics |
| Source mutation | Do not mutate source while pipeline runs, unless concurrent structure allows it with defined semantics | Avoids data races/undefined behavior |
| Exception propagation | If consumer throws, exception must surface | Do not swallow exceptions and pretend stream succeeded |
| Reuse | Never reuse consumed Spliterator/Stream | Reuse yields missing data, empty results, or errors |
| Determinism | Run repeatedly; compare against reference implementation | Uncovers bugs triggered only under different task splits |

**Note:** for **unordered** sources, comparing plain `Set`s can miss duplicate-element bugs. Compare **multisets** or frequency maps if duplicates are valid. For `ORDERED` sources, positional `int[]` comparison is the most direct check.

## 8. Complete Java program (runs on JDK 17+)

Create file **`StreamSupportSourceDemo.java`** below. The code uses Java 8 APIs with no external dependencies.

The program self-checks six source sizes, recursively splits via `trySplit()`, compares sequential vs. parallel outputs, verifies `SIZED/SUBSIZED`, and demonstrates the difference between an eagerly constructed spliterator and the supplier overload.

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class StreamSupportSourceDemo {

    static final class RangeSpliterator implements Spliterator.OfInt {
        static final int FLAGS = Spliterator.ORDERED | Spliterator.SIZED
                | Spliterator.SUBSIZED | Spliterator.IMMUTABLE
                | Spliterator.NONNULL;

        private int index;
        private final int fence;

        RangeSpliterator(int startInclusive, int endExclusive) {
            if (startInclusive < 0 || endExclusive < startInclusive) {
                throw new IllegalArgumentException("invalid range");
            }
            index = startInclusive;
            fence = endExclusive;
        }

        @Override
        public OfInt trySplit() {
            int mid = index + (fence - index) / 2;
            if (mid == index) {
                return null;
            }
            OfInt prefix = new RangeSpliterator(index, mid);
            index = mid;
            return prefix;
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action);
            if (index >= fence) {
                return false;
            }
            action.accept(index++);
            return true;
        }

        @Override
        public void forEachRemaining(IntConsumer action) {
            Objects.requireNonNull(action);
            while (index < fence) {
                action.accept(index++);
            }
        }

        @Override
        public long estimateSize() {
            return (long) fence - index;
        }

        @Override
        public int characteristics() {
            return FLAGS;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // Traverse all split branches, always processing prefix before suffix.
    static void drainInOrder(Spliterator.OfInt source, List<Integer> out) {
        long before = source.estimateSize();
        Spliterator.OfInt prefix = source.trySplit();

        if (prefix == null) {
            source.forEachRemaining((IntConsumer) out::add);
            return;
        }

        check(before == prefix.estimateSize() + source.estimateSize(),
                "split sizes");
        drainInOrder(prefix, out);
        drainInOrder(source, out);
    }

    public static void main(String[] args) {
        int[] sizes = {0, 1, 2, 3, 17, 10_000};

        for (int size : sizes) {
            int[] expected = IntStream.range(0, size).toArray();

            RangeSpliterator probe = new RangeSpliterator(0, size);
            check(probe.hasCharacteristics(RangeSpliterator.FLAGS), "flags");
            check(probe.getExactSizeIfKnown() == size, "exact size");

            int[] sequential = StreamSupport.intStream(
                    new RangeSpliterator(0, size), false).toArray();
            int[] parallel = StreamSupport.intStream(
                    new RangeSpliterator(0, size), true).toArray();

            List<Integer> manuallySplit = new ArrayList<>();
            drainInOrder(new RangeSpliterator(0, size), manuallySplit);
            int[] manual = manuallySplit.stream()
                    .mapToInt(Integer::intValue).toArray();

            check(Arrays.equals(expected, sequential),
                    "sequential " + size);
            check(Arrays.equals(expected, parallel),
                    "parallel " + size);
            check(Arrays.equals(expected, manual),
                    "split " + size);
        }

        int[] bound = {3};
        IntStream direct = StreamSupport.intStream(
                new RangeSpliterator(0, bound[0]), false);
        IntStream deferred = StreamSupport.intStream(
                () -> new RangeSpliterator(0, bound[0]),
                RangeSpliterator.FLAGS, false);

        bound[0] = 5; // Modify only before starting the terminal operation.

        System.out.println("cases passed: " + sizes.length);
        System.out.println("parallel ordered: " + Arrays.toString(
                StreamSupport.intStream(
                        new RangeSpliterator(0, 8), true).toArray()));
        System.out.println("parallel sum: " + StreamSupport.intStream(
                new RangeSpliterator(0, 10_000), true)
                .asLongStream().sum());
        System.out.println("direct snapshot: " +
                Arrays.toString(direct.toArray()));
        System.out.println("supplier deferred: " +
                Arrays.toString(deferred.toArray()));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 StreamSupportSourceDemo.java
java StreamSupportSourceDemo
```

**Expected standard output** — if any `check(...)` fails, the program throws `AssertionError` instead of printing full output:

```text
cases passed: 6
parallel ordered: [0, 1, 2, 3, 4, 5, 6, 7]
parallel sum: 49995000
direct snapshot: [0, 1, 2]
supplier deferred: [0, 1, 2, 3, 4]
```

Explanation:

1. Six sizes `0, 1, 2, 3, 17, 10_000` are verified three ways: sequential stream, parallel stream, and manual splitting/traversal. Positional array comparison catches duplicates, omissions, or ordering errors.
2. `drainInOrder` calls `trySplit` until no further split is possible; each time it verifies the sum of both branches' sizes equals the pre-split size. This is an actual runtime check of `SIZED/SUBSIZED`, not merely reading flags.
3. `parallel ordered` outputs 0 through 7 in order even with `parallel = true`, because the source is `ORDERED` and `toArray()` preserves encounter order.
4. `parallel sum` equals `0 + 1 + ... + 9999 = 49,995,000`; using `asLongStream()` computes the sum in `long`, avoiding `int` overflow limits if the data scale grows.
5. `direct snapshot` and `supplier deferred` differ because of **when `RangeSpliterator` was constructed**, not because one overload automatically blocks all source mutations.

Here `trySplit()` only updates `index` on the original spliterator and creates a new prefix spliterator. Each branch owns separate state after splitting, so no two threads concurrently mutate the same `index` to traverse range branches.

## 9. Extending to `Stream<T>` and real-world sources

If a source already provides a reliable `Spliterator<T>`, creating a reference stream is concise:

```java
List<String> words = Arrays.asList("a", "b", "c");

List<String> copy = StreamSupport
    .stream(words.spliterator(), true)
    .collect(Collectors.toList());

// copy = [a, b, c] because the List source has encounter order.
```

This standalone snippet needs `import java.util.*;` and `import java.util.stream.*;`. However, for a regular `List`, `words.parallelStream()` expresses intent more clearly and avoids unnecessary low-level plumbing.

### Primitive sources and avoiding boxing

If data is genuinely `int`, `long`, or `double`, prefer `Spliterator.OfInt`/`OfLong`/`OfDouble` and `StreamSupport.intStream/longStream/doubleStream`. Immediately turning a primitive source into `Stream<Integer>` can box many elements, adding memory/CPU overhead.

Example:

```java
long total = StreamSupport.intStream(
        new RangeSpliterator(0, 10_000), true)
    .asLongStream()
    .sum();
```

This code avoids boxing every `int` while summing and still leverages source splitting.

### Mutable data sources, iterators, or I/O

- Sources that may structurally change before terminal execution yet **lack late-binding**: consider the `Supplier` overload to instantiate the spliterator at the right time; ensure the passed `characteristics` mask matches accurately.
- Sources supporting single-pass traversal, like file-reading iterators or cursors: `trySplit` may be ineffective. `parallel = true` **does not turn every iterator into a usefully parallel source**.
- Resource-backed sources like files/sockets: `Stream` is `AutoCloseable`, yet a stream built from a custom spliterator **does not automatically close custom resources without explicit close integration**. Manage resource lifecycles and consider `onClose(...)`/`try-with-resources` where appropriate.
- For ordinary mutable sources, **never modify the source from `map`/`filter`/`forEach`** operations traversing it. If the structure supports concurrent updates, identify the source's own consistency policy and never promise every element appears once under arbitrary update schedules unless the API guarantees it.

`StreamSupport` is the bridge between source and pipeline; it **does not repair a `Spliterator` with a broken contract** or magically create a safe snapshot for concurrently mutating sources.

## 10. Common mistakes and fixes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Setting `parallel=true` and assuming multiple threads always run | `trySplit` may not split, source small, scheduler environment-dependent | Check `isParallel()` for mode, benchmark separately for actual parallelism |
| `trySplit` returning elements still kept in original spliterator | Duplicate data | After splitting, parts are **disjoint** and combine to unconsumed source |
| `trySplit` not returning a strict prefix while declaring `ORDERED` | `findFirst`/`toArray` can yield out-of-order results | Child branch returns prefix, parent keeps remainder |
| Always returning `this` or a non-shrinking branch | Infinite splits, contention, or lost elements | Distinct branch objects shrinking toward `null` |
| Declaring `SIZED` when size is only an estimate | Stream optimizations may trust inaccurate counts | Omit `SIZED` without an exact guarantee |
| Declaring `SUBSIZED` when child sizes are unknown | Violates contract for every descendant | Enable only when every child branch is also `SIZED | SUBSIZED` |
| Enabling `CONCURRENT` hoping for faster parallel | Flag is for **concurrently updatable sources**, not a parallel requirement | Enable only when source has a proper concurrent update policy |
| Passing characteristics to `Supplier` overload differing from actual | API specifies undefined behavior | Declare exact **complete** characteristics mask of created spliterator |
| Reusing one traversed spliterator for both sequential and parallel | Source already consumed, missing data | Create a **fresh spliterator for each test** |
| Checking only `sum` or `count` | Sum can miss simultaneous drop + duplicate; count may skip traversal | Compare element-by-element/multiset and test manual splits |
| Using `peek` to assert traversed element count | Runtime may skip callback during optimization | Use terminal `toArray` and verify output contents |
| Using `forEach(System.out::println)` and expecting ordered output | `forEach` does not promise encounter order in parallel | Use `forEachOrdered` if needed, or test `toArray` |
| Letting multiple threads mutate one non-thread-safe `Spliterator` | Races on cursor position and state | Split cleanly, hand each spliterator to one thread at a time |
| Modifying ordinary source while terminal operation runs | Wrong data, errors, or undefined behavior | Keep source stable; use concurrent sources only with proper contracts |
| Using `StreamSupport` for every `List` | Unnecessary complexity | Use `list.stream()` or `list.parallelStream()` |
| Benchmarking once on a personal laptop | Results noisy from JIT, GC, data size, CPU | Use controlled repeated measurements; JMH for reliable benchmarks |

## 11. Self-practice exercises

**Exercise 1 — Fixing a data-losing `trySplit`.** A spliterator represents `[0, 10)`; `trySplit` returns `[0, 5)` while advancing the original source's index to `6`. What happens?

**Answer:** Element `5` is lost: prefix yields 0..4, while the original keeps only 6..9. Set the original source's index to the exact midpoint `5` and verify concatenating both branches returns 0..9.

**Exercise 2 — Identifying an insufficient test.** Why does `StreamSupport.intStream(custom, true).sum() == expectedSum` fail to prove the source is correct?

**Answer:** One element could be dropped and another duplicated or shifted by an offsetting amount without changing the sum. You must compare all elements fully (array by position if `ORDERED`, multiset if unordered), and test `trySplit` directly.

**Exercise 3 — Checking sizing.** A spliterator reports `SUBSIZED`; pre-split size is 100, post-split prefix size is 40 and suffix size is 50. Is this valid?

**Answer:** Not for a `SUBSIZED` source with no intervening traversal or valid structural edit between measurements: 40+50=90 does not equal 100. Fix the size/split logic or stop declaring an unmet characteristic.

**Exercise 4 — Why isn't `Supplier` an anti-race solution?** A program builds a stream via `StreamSupport.stream(supplier, flags, true)`, then mutates an `ArrayList` while the terminal operation is processing. Is that safe?

**Answer:** Not by default. Supplier only defers acquiring the source until the terminal operation begins; it does not synchronize `ArrayList` or validate structural source mutations during traversal.

**Exercise 5 — When to use `parallel = false`?** A source reads messages one by one from a socket, does not support splitting, and per-element processing is very lightweight.

**Answer:** Normally start sequentially, because a parallel stream may bring no benefit while source traversal remains a bottleneck. If parallel message processing is needed, decouple I/O reading from processing using a queued/backpressured architecture and measure actual performance.

**Exercise 6 — Characteristic flags.** An ascending source `0..99` is immutable, ordered, has exact size, and splits by taking the first half. Can it declare `ORDERED | SIZED | SUBSIZED | IMMUTABLE | NONNULL`?

**Answer:** Yes, provided both traversal and `trySplit` actually uphold these guarantees. Do not add `CONCURRENT`: having branches processed in parallel does not mean the source structure supports concurrent structural updates.

## 12. Checklist before putting a custom stream source into production

- [ ] Source and element bounds are clearly defined (limits, ordering, mutability).
- [ ] `tryAdvance`/`forEachRemaining` emit exact remaining elements without duplicates or gaps.
- [ ] `trySplit` returns a **disjoint** part and shrinks remaining work; with `ORDERED` always a strict prefix.
- [ ] `estimateSize`, `SIZED`, `SUBSIZED` are consistent across every branch.
- [ ] Only declare `IMMUTABLE`, `CONCURRENT`, `DISTINCT`, `SORTED`, `NONNULL` when genuinely valid.
- [ ] Each test constructs a fresh spliterator; compare sequential/parallel results and manual splits.
- [ ] Test empty, single-element, even/odd, large sizes, and valid domain boundaries.
- [ ] Do not rely on thread counts, `forEach` order, or one-off timing to assert correctness.
- [ ] For the `Supplier` overload, passed `characteristics` exactly match the supplied spliterator's mask.
- [ ] No unsynchronized shared mutable state, or concurrent source has a clear contract.
- [ ] Measured on representative data before concluding parallel brings benefits.
- [ ] If the source holds resources, proper lifecycle closing is implemented.

### Official API references, still applicable

- [`StreamSupport` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/StreamSupport.html): overloads for `stream`, `intStream`, `longStream`, `doubleStream`, using `Supplier`, and exact characteristic rules.
- [`Spliterator` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html): `trySplit`, `estimateSize`, `ORDERED`, `SIZED`, `SUBSIZED`, and sizing/ordering rules.
- [`Stream` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): terminal operations, encounter order, non-interference, and callback-skipping optimizations.
- [`java.util.stream` — Java SE 26 package documentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html): stream sources, parallelism, and processing constraints.
- [Java SE 27 Release Notes (15/09/2026)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): reference against current Java releases. APIs used in this lesson remain usable on modern JDKs.
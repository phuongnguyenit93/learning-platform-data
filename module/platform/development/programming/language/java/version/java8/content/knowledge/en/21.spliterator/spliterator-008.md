# Spliterators, AbstractSpliterator, and Custom Stream Sources (Java 8)

Java Streams receive data via a **`Spliterator<T>`** object: it knows how to retrieve the next element, can split work into independent parts, and describes certain characteristics of the source. When data does not come from a standard `Collection.stream()` — for example, an `Iterator` from another library, an array, a line-by-line reader, or a custom-generated source — Java provides the **`java.util.Spliterators`** utility class, the **`Spliterators.AbstractSpliterator<T>`** base class, and **`StreamSupport.stream(...)` / `StreamSupport.intStream(...)`** to build Streams.

The content below uses Java 8 APIs that **remain applicable in current JDKs**. The goal is to know when to pick a built-in factory before writing a custom Spliterator; when writing your own, you must guarantee **no elements are lost or duplicated during splits**, declare accurate characteristics, and manage source resources.

## 1. Four easily confused types

| Name | Role | Example |
| --- | --- | --- |
| `Spliterator<T>` | Interface for traversing and optionally splitting a source into multiple parts | `tryAdvance`, `trySplit`, `estimateSize`, `characteristics` |
| `Spliterators` | Utility class with factories and adapters from iterators/arrays | `spliteratorUnknownSize(iterator, flags)`, `spliterator(array, flags)` |
| `Spliterators.AbstractSpliterator<T>` | Base class helping build a custom Spliterator, with default batch-based splitting | Subclass and implement `tryAdvance` |
| `StreamSupport` | Creates a Stream from a Spliterator or a Spliterator supplier | `stream(spliterator, false)`, `intStream(ofInt, true)` |

Example data flow:

```text
Source outside Java Collections
       │
       ├─ Iterator / array / predetermined data
       │       └─ Spliterators.spliterator...
       │
       ├─ Sequential line-by-line reader
       │       └─ extends AbstractSpliterator<T>
       │
       └─ Index-splittable source
               └─ implements Spliterator<T> / Spliterator.OfInt
                       │
                       ▼
        StreamSupport.stream(spliterator, parallel)
                       │
              filter / map / ...
                       │
             collect / sum / count
```

**Important distinction:** `Iterator` mainly provides sequential element-by-element traversal, whereas `Spliterator` can report source characteristics and **split untraversed elements** into multiple Spliterators. However, having `trySplit()` does not mean parallel execution will always be faster.

## 2. Minimal contract of Spliterator

A `Spliterator<T>` has four core methods:

```java
// Summarized signatures for learning the API, not a standalone Java program.
boolean tryAdvance(Consumer<? super T> action);
Spliterator<T> trySplit();
long estimateSize();
int characteristics();
```

Exact meanings:

1. **`tryAdvance(action)`**: if an element remains, calls `action.accept(element)` **exactly once** and returns `true`; if exhausted, returns `false` and **does not invoke** the action. If the action throws an exception, the exception is propagated to the caller.
2. **`trySplit()`**: may return a new Spliterator managing **a portion of the untraversed** source; the current object retains the remainder. Returns `null` if it cannot or chooses not to split further. The two parts must be **non-overlapping** and drop no elements.
3. **`estimateSize()`**: estimates remaining elements, or `Long.MAX_VALUE` when unknown. Never casually declare an exact size if the source may mutate or the counter is inaccurate.
4. **`characteristics()`**: returns a bitmask of commitments such as `ORDERED`, `SIZED`, `SUBSIZED`, `DISTINCT`. These bits are not mere comments: the Stream framework can **optimize based on them**, so inaccurate declarations can yield wrong results.

Other methods such as `forEachRemaining`, `getExactSizeIfKnown`, `hasCharacteristics`, and `getComparator` assist traversal or inspecting characteristics. `getExactSizeIfKnown()` returns the exact size when `SIZED` is present, otherwise `-1L`.

A Spliterator is normally created for **single-pass traversal**. Likewise, a `Stream` that has run a terminal operation must not be reused; to run two computations, create a fresh Spliterator/Stream from the source when the source permits.

## 3. Using Spliterators factories when a standard source exists

Never write a custom class if a factory can be used directly:

| Java 8 Factory | Input | When to use |
| --- | --- | --- |
| `Spliterators.spliterator(array, characteristics)` | Reference array or primitive array with matching overloads | Exact-size source, split by index range |
| `Spliterators.spliterator(iterator, size, characteristics)` | Iterator and **exact** element count | Have an iterator + reliable remaining element count |
| `Spliterators.spliteratorUnknownSize(iterator, characteristics)` | Iterator of **unknown size** | Cursor/iterator producing data incrementally |
| `Spliterators.spliterator(collection, characteristics)` | Collection | When a tailored wrapper is needed; normally prefer `collection.spliterator()` if available |
| `Spliterators.emptySpliterator()` | No data | Need an empty Spliterator |
| `Spliterators.iterator(spliterator)` | Spliterator | Need an adapter back to Iterator |

Overloads for primitive types like `int[]`, `long[]`, `double[]` provide `Spliterator.OfInt`, `OfLong`, `OfDouble` respectively. Combined with `StreamSupport.intStream`/`longStream`/`doubleStream`, they avoid boxing each value as in `Stream<Integer>`.

**If you already have a `List<T>`**, the normal approach is `list.stream()` or `list.parallelStream()`. The `Spliterators` class is most useful when integrating low-level sources, not replacing everyday Stream creation.

### Known size vs. unknown size

When exact size is known, pass the count of **elements actually remaining in the iterator**, not a guessed figure. The factory may set `SIZED`/`SUBSIZED` per contract, so a wrong declared size can misguide count-based optimizations.

If exact size is unknown, use `spliteratorUnknownSize`. It clears `SIZED`/`SUBSIZED` from characteristics so the framework will not rely on exact sizing. **Never pass `Long.MAX_VALUE` to the `size`-taking overload to fake an unknown size**; pick the factory meant for unknown sizes.

## 4. Example 1 — Turning an Iterator, array, and primitive array into a Stream

File **`SpliteratorsFactoriesDemo.java`** (Java 8+):

```java
import java.util.*;
import java.util.stream.*;

public class SpliteratorsFactoriesDemo {
    public static void main(String[] args) {
        List<String> input = Arrays.asList("alpha", "beta", "gamma");

        // Iterator whose size is unknown when designing the adapter.
        Spliterator<String> unknown =
            Spliterators.spliteratorUnknownSize(
                input.iterator(),
                Spliterator.ORDERED | Spliterator.NONNULL);

        System.out.println("unknownExactSize="
            + unknown.getExactSizeIfKnown());
        System.out.println("iteratorValues=" +
            StreamSupport.stream(unknown, false)
                .collect(Collectors.toList()));

        // Here the remaining element count is known accurately.
        List<Integer> knownInput = Arrays.asList(10, 20, 30);
        Spliterator<Integer> known = Spliterators.spliterator(
            knownInput.iterator(), knownInput.size(),
            Spliterator.ORDERED | Spliterator.NONNULL);

        System.out.println("knownExactSize="
            + known.getExactSizeIfKnown());
        System.out.println("knownValues=" +
            StreamSupport.stream(known, false)
                .collect(Collectors.toList()));

        // Primitive Spliterator.OfInt: no boxed Integer needed.
        int[] numbers = {2, 4, 6};
        Spliterator.OfInt primitive =
            Spliterators.spliterator(numbers, Spliterator.ORDERED);

        System.out.println("primitiveExactSize="
            + primitive.getExactSizeIfKnown());
        System.out.println("primitiveSum=" +
            StreamSupport.intStream(primitive, true).sum());

        Spliterator<String> array = Spliterators.spliterator(
            new String[]{"red", "blue"},
            Spliterator.ORDERED | Spliterator.NONNULL);

        System.out.println("arrayValues=" +
            StreamSupport.stream(array, false)
                .collect(Collectors.toList()));
    }
}
```

Run:

```bash
javac -encoding UTF-8 SpliteratorsFactoriesDemo.java
java SpliteratorsFactoriesDemo
```

Verified output:

```text
unknownExactSize=-1
iteratorValues=[alpha, beta, gamma]
knownExactSize=3
knownValues=[10, 20, 30]
primitiveExactSize=3
primitiveSum=12
arrayValues=[red, blue]
```

Key takeaways:

- `unknownExactSize=-1` **does not mean the source is empty**. It simply means exact size is not declared; all three elements are still traversed.
- `knownExactSize=3` uses an accurately supplied size. If the iterator has already been partially consumed, you must pass the **remaining element count**, not the initial size.
- For primitive arrays, `Spliterators.spliterator(int[], ...)` produces `OfInt`; `StreamSupport.intStream(..., true)` creates a primitive Stream capable of parallel execution.
- The `NONNULL` flag is accurate for the example's string data. **Never attach `NONNULL` to an array/iterator that might contain null**.
- Calling `StreamSupport.stream(spliterator, false)` creates a sequential Stream; passing `true` requests parallel mode, without guaranteeing speedup.

## 5. Spliterator characteristics: declare only what you can guarantee

The `characteristics` bitmask can dictate optimization behavior and splitting costs:

| Characteristic | Commitment to uphold | Note |
| --- | --- | --- |
| `ORDERED` | Elements have a defined **encounter order** | For ordered sources, `trySplit` must return a prefix per order rules |
| `SIZED` | `estimateSize()` gives exact remaining count before splitting per contract | Do not use when only an approximate estimate is known |
| `SUBSIZED` | Every Spliterator obtained via splitting also satisfies `SIZED`/`SUBSIZED` | Useful for index-based splitting, though a strong commitment |
| `DISTINCT` | Elements do not duplicate under `equals` | Do not set if two equal elements could be emitted |
| `SORTED` | Elements follow a defined sort criterion | If declared, `getComparator()` must be valid: `null` for natural order or a matching Comparator |
| `NONNULL` | No null elements | If source can emit null, omit this flag |
| `IMMUTABLE` | Source cannot be structurally modified during traversal | Do not set on collections mutable externally |
| `CONCURRENT` | Source permits concurrent modification under its own contract | Do not set merely because the Stream will run in parallel |

In particular:

- `ORDERED` differs from `SORTED`. A list of names recorded chronologically has encounter order, yet is not necessarily sorted alphabetically.
- `SIZED` is not enough to assert all split parts know exact sizes; declare `SUBSIZED` only if **every split branch** satisfies that rule too.
- `DISTINCT` and `SORTED` describe **actual data properties**, not requests for the framework to deduplicate or sort automatically.
- If `SORTED` is present, failing to implement `getComparator()` properly can break ordering checks.
- With `Spliterators.AbstractSpliterator`, if you pass the `SIZED` flag, the base class may automatically add `SUBSIZED`; therefore **never declare SIZED unless you satisfy the splitting contract**.
- Inaccurate characteristics can cause bugs subtler than an exception: the framework may skip traversing elements to compute `count()` when trusting a known size, or optimize intermediate operations based on flags.

More flags is not always better. **Fewer, accurate flags** are far safer than many inaccurate ones. Treat each characteristic as a promise that must be tested.

## 6. When to extend AbstractSpliterator?

`Spliterators.AbstractSpliterator<T>` is a base class meant for sources that **are convenient to traverse only one element at a time**:

```java
// Illustrative code skeleton, lacks a data source so not standalone compilable.
final class MySpliterator
        extends Spliterators.AbstractSpliterator<MyItem> {

    MySpliterator() {
        super(Long.MAX_VALUE, Spliterator.ORDERED);
    }

    @Override
    public boolean tryAdvance(Consumer<? super MyItem> action) {
        // Read one item from source then invoke action.accept(item).
        // Return true when an item was emitted, false at end of source.
    }
}
```

Constructor arguments:

- Parameter `est` is the **estimated size**. If the count is truly unknown, pass `Long.MAX_VALUE`.
- The second parameter is the `characteristics` genuinely guaranteed; for example, a sequential text-line source might use `ORDERED | NONNULL`.
- The base class supplies `estimateSize()`, `characteristics()`, and a default `trySplit()` strategy that **buffers elements into batches**. It typically increases batch sizes on subsequent splits to support limited parallelism.
- You still must implement `tryAdvance(Consumer<? super T>)` per contract; for this code, that reads the source and delivers elements downstream.

### The default splitting strategy has trade-offs

`AbstractSpliterator.trySplit()` cannot jump to the middle of a sequentially-read source. It may **call tryAdvance multiple times**, accumulate a batch of elements into an array, and return a Spliterator over that batch. Consequently:

- **Pros:** minimal code to write, provides a basic split mechanism even when the source is strictly sequential.
- **Limits:** pulling input batches can still be a **sequential bottleneck**; buffer allocation costs memory; very large inputs or slow I/O do not magically become evenly splittable.
- **No speedup guarantee:** if batch creation overhead outweighs per-element processing gains, `parallelStream` can be slower.
- **Prefer writing your own trySplit** if the source has natural split boundaries, such as an array, integer range, file segment, or indexed blocks.

Beginners often think “extending AbstractSpliterator automatically optimizes for parallel”. In reality, it merely offers a **default splitting strategy** with specific trade-offs.

## 7. Example 2 — AbstractSpliterator for a line-by-line reader

Suppose data comes from a `BufferedReader`: line count is unknown upfront, and only the next line is available via `readLine()`. We build a Spliterator emitting **raw lines**, then let Stream normalize and drop blank lines.

File **`AbstractLineSourceDemo.java`** (Java 8+):

```java
import java.io.*;
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class AbstractLineSourceDemo {
    static final class BufferedLineSpliterator
            extends Spliterators.AbstractSpliterator<String> {
        private final BufferedReader reader;

        BufferedLineSpliterator(BufferedReader reader) {
            super(Long.MAX_VALUE,
                Spliterator.ORDERED | Spliterator.NONNULL);
            this.reader = Objects.requireNonNull(reader);
        }

        @Override
        public boolean tryAdvance(Consumer<? super String> action) {
            Objects.requireNonNull(action);
            try {
                String line = reader.readLine();
                if (line == null) return false;

                action.accept(line);
                return true;
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        try (BufferedReader reader = new BufferedReader(
                new StringReader("alpha\n\n beta \ncharlie\n"))) {

            Spliterator<String> lines =
                new BufferedLineSpliterator(reader);

            System.out.println("exactSize="
                + lines.getExactSizeIfKnown());

            List<String> cleaned =
                StreamSupport.stream(lines, false)
                    .map(String::trim)
                    .filter(s -> !s.isEmpty())
                    .collect(Collectors.toList());

            System.out.println("cleaned=" + cleaned);
        }
    }
}
```

```bash
javac -encoding UTF-8 AbstractLineSourceDemo.java
java AbstractLineSourceDemo
```

```text
exactSize=-1
cleaned=[alpha, beta, charlie]
```

**Explanation:**

1. `BufferedReader.readLine()` returns a non-null string while data remains, and null at EOF. Thus `NONNULL` is an accurate commitment for **emitted elements**.
2. `tryAdvance` calls `action.accept(line)` **once** per line; blank lines are still emitted as empty strings. `filter` handles blank lines in the pipeline without breaking the “one tryAdvance emits one element” contract.
3. The source preserves line order, so `ORDERED` is declared. Size is unknown upfront, so **`SIZED` is omitted**.
4. `readLine()` can throw `IOException` (checked exception), yet `Spliterator.tryAdvance` declares no checked exceptions. Here, errors are wrapped in `UncheckedIOException` to propagate, **rather than silently skipping failing lines**.
5. `try (BufferedReader reader = ...)` closes the reader with the right lifecycle. Running a terminal operation or `Stream.close()` **does not automatically close** external resources unless you attach lifecycle handling or close explicitly.
6. The example input uses `StringReader` so it runs without external files. With real files or sockets, define ownership, error reporting, and closing timing properly.

**Performance limitation:** sequential readers like `BufferedReader` do not truly split cleanly by address/offset. `AbstractSpliterator` can buffer batches for `trySplit()`, yet I/O reading remains hard to parallelize; running parallel is not guaranteed to help. For large files, using an appropriate line-reading API with resource management or tailored block processing is often more effective than wrapping a single reader in a spliterator.

## 8. Implementing trySplit yourself when a source can split evenly

A source with **index boundaries** can usually split naturally without pre-reading many elements. Consider the integer range `[startInclusive, endExclusive)`:

```text
Original source: [0,1,2,3,4,5,6,7,8,9]    size=10
                        │
                    trySplit()
                        │
             ┌──────────┴──────────┐
        returned prefix         original remainder
         [0,1,2,3,4]               [5,6,7,8,9]
              size=5                  size=5
```

To preserve `ORDERED`, the object returned by `trySplit()` must keep the **prefix of untraversed elements**, while the current object keeps the trailing part. Never swap them just because summation wouldn't notice; an ordered pipeline collecting into a List needs encounter-order fidelity.

To satisfy `SIZED | SUBSIZED`:

- `estimateSize()` always equals the exact untraversed element count of that Spliterator.
- Immediately after splitting, the sum of the two parts' sizes equals the original's size immediately before splitting (with no intervening traversal).
- Every further-split branch also reports exact sizes.
- Each successful `tryAdvance` call decreases the remaining size by exactly one element.

If you cannot uphold all of these, **do not declare SUBSIZED/SIZED** just for speed.

## 9. Example 3 — `Spliterator.OfInt` with balanced trySplit

The program below implements `Spliterator.OfInt` for an ascending integer range. The output is a primitive `IntStream`, avoiding boxing when emitting elements; only display formatting uses `boxed()` to build a List.

File **`BalancedRangeSpliteratorDemo.java`**:

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class BalancedRangeSpliteratorDemo {
    static final class RangeOfInt implements Spliterator.OfInt {
        private int current;
        private final int endExclusive;

        RangeOfInt(int startInclusive, int endExclusive) {
            if (startInclusive > endExclusive) {
                throw new IllegalArgumentException("invalid range");
            }
            this.current = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action);
            if (current >= endExclusive) return false;

            action.accept(current++);
            return true;
        }

        @Override
        public Spliterator.OfInt trySplit() {
            int lo = current;
            int mid = lo + (endExclusive - lo) / 2;
            if (mid <= lo) return null;

            current = mid;
            return new RangeOfInt(lo, mid);
        }

        @Override
        public long estimateSize() {
            return (long) endExclusive - current;
        }

        @Override
        public int characteristics() {
            return Spliterator.ORDERED
                | Spliterator.DISTINCT
                | Spliterator.SIZED
                | Spliterator.SUBSIZED
                | Spliterator.NONNULL
                | Spliterator.IMMUTABLE;
        }
    }

    public static void main(String[] args) {
        Spliterator.OfInt right = new RangeOfInt(0, 10);
        Spliterator.OfInt left = right.trySplit();

        if (left == null || left.estimateSize() != 5
                || right.estimateSize() != 5) {
            throw new AssertionError("incorrect split");
        }

        List<Integer> ordered =
            StreamSupport.intStream(new RangeOfInt(0, 10), true)
                .boxed()
                .collect(Collectors.toList());

        List<Integer> expected =
            Arrays.asList(0, 1, 2, 3, 4, 5, 6, 7, 8, 9);

        if (!expected.equals(ordered)) {
            throw new AssertionError(
                "ordered parallel result differs");
        }

        int sum = StreamSupport.intStream(
            new RangeOfInt(0, 10), true).sum();

        if (sum != 45) {
            throw new AssertionError("wrong sum");
        }

        System.out.println("leftSize=" + left.estimateSize());
        System.out.println("rightSize=" + right.estimateSize());
        System.out.println("orderedParallel=" + ordered);
        System.out.println("sum=" + sum);
    }
}
```

```bash
javac -encoding UTF-8 BalancedRangeSpliteratorDemo.java
java BalancedRangeSpliteratorDemo
```

```text
leftSize=5
rightSize=5
orderedParallel=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
sum=45
```

**Analysis:**

- `RangeOfInt(0,10)` has ten values: 0–9, excluding 10.
- `trySplit()` creates `RangeOfInt(lo,mid)` for the **prefix**, and advances the current object to start at `mid` for the **suffix**.
- Once the range has at most one element, `trySplit()` returns null; that is valid.
- `estimateSize()` casts `endExclusive` to `long` before subtracting; for valid `int` ranges in the example, the result is non-negative and exact.
- `SIZED | SUBSIZED` is valid because every half of an index range knows its exact element count.
- `DISTINCT` is valid because integer values in the same range are unique; `NONNULL` holds because elements are primitive `int`; `IMMUTABLE` holds because the source is an immutable range specification with no mutable backing container.
- Although the numbers ascend, the example **does not declare SORTED**; if declaring that characteristic in another implementation, you must also implement the `getComparator()` contract. There is no need to declare flags that do not serve the problem.
- `StreamSupport.intStream(..., true)` can split the source to run in parallel; `collect(toList())` from an ordered stream still yields the exact sequence in encounter order. Summation is also exact on the small example.

**When do you not need to write this class yourself?** To generate integers from 0 to 9 in applications, **`IntStream.range(0,10)`** is built in, simpler, and optimized. Custom code is shown to teach the splitting contract clearly — not as a recommendation to replace `IntStream.range` in production.

## 10. Comparing factories, AbstractSpliterator, and custom implementations

| Criterion | `Spliterators` Factories | `AbstractSpliterator` | Custom `Spliterator` implementation |
| --- | --- | --- | --- |
| Code volume | Low | Moderate | High |
| Typical sources | Arrays, Iterators, Collections | Sequential readers/cursors | Index ranges, clearly bounded blocks |
| Must implement `tryAdvance`? | No | **Yes** | **Yes** |
| Must implement `trySplit`? | No, handled by factory | Optional, has batch splitting | Must write yourself if splittable; may return null |
| Can run parallel? | Yes, depending on source splittability | Yes, though batch splitting has trade-offs | Yes, if splitting is designed properly |
| Knows exact size? | Depends on factory/source | Depends on `est` and valid flags | Depends on the source contract you manage |
| Main risks | Wrong size/flags declared | Buggy `tryAdvance`, I/O, slow batching | Overlapping or missing splits, wrong characteristics |

**Pragmatic rule:** start from the highest-level built-in API available. If `Collection.stream()` solves the problem, do not drop down to Spliterator. If the source only exposes an Iterator, use a factory. If the source generates elements sequentially, consider AbstractSpliterator. Write a full custom Spliterator only when you have clear requirements around splitting, ordering, sizing, or performance.

## 11. Source lifecycle: binding, data mutation, and resources

### 11.1. Stream does not own every underlying resource

`StreamSupport.stream(spliterator, false)` **does not automatically know how to close** an application-opened `BufferedReader`, network connection, or data cursor. If the source uses closeable resources, clearly design ownership:

- Manage with `try-with-resources` surrounding both Stream creation and consumption, as in the line-reading example.
- Or, where appropriate, bind the Stream's lifecycle with `onClose(...)` to a contract-compliant close handler. Note that a Stream does not auto-close merely because its terminal operation finishes; the caller must still close the Stream to trigger close handlers.
- Never return a Stream backed by a reader outside its `try-with-resources` block for later traversal: the reader may already be closed.
- For resources that can throw on close, make your API choice and error propagation strategy explicit. Never silently swallow close errors.

A `Spliterator` **is not** an `AutoCloseable`. Saying “I created a Stream from a Spliterator” does not solve resource management.

### 11.2. Late-binding and non-interference

Some Spliterators are **late-binding** (binding to data/source only when traversal, splitting, or size estimation starts), while others bind to a specific iterator/cursor immediately upon creation. Never assume all factories share the same late-binding behavior.

When a source **does not support concurrent modification**, avoid structurally modifying the data from the start of traversal until completion. Do not rely on every violation throwing `ConcurrentModificationException`: fail-fast is best-effort on many sources, not a synchronization guarantee.

If the source mutates while the pipeline runs, results may be inconsistent unless the Spliterator/collection has a well-defined **CONCURRENT or snapshot contract**. Setting `parallel=true` does not make a mutable source thread-safe.

### 11.3. Using Supplier when you need to defer Spliterator creation

Java 8 provides the overload:

```java
// API signature, not a standalone program.
Stream<T> StreamSupport.stream(
    Supplier<? extends Spliterator<T>> supplier,
    int characteristics,
    boolean parallel
);
```

The `Supplier` overload defers acquiring the Spliterator until the terminal operation begins; useful for narrowing the window during which data modifications might occur on some sources. **The supplied `characteristics` must match the Spliterator returned by the supplier**; otherwise, behavior is undefined per contract.

You still must design for single-use sources and resource lifecycles. A Supplier does not automatically make an I/O source reusable, immutable, or self-closing.

## 12. Testing a custom Spliterator: prioritize data invariants

For a custom `trySplit`, do not only verify element counts with `count()`; verify **the exact elements and encounter order** if `ORDERED` is present.

Recommended test matrix:

| Scenario | What to verify |
| --- | --- |
| Empty source | `tryAdvance` returns false without calling action; `trySplit` may return null |
| Single element | Emitted exactly once, no duplicates; terminates afterward |
| Multiple elements | Sequential traversal yields exact source data |
| Single split | Prefix + suffix results reconstruct full source in order |
| Multi-level split | All branches disjoint, no gaps/duplicates |
| `SIZED/SUBSIZED` | Every branch reports exact remaining count before and after traversal |
| Ordered source | `parallel` and `sequential` match when terminal operation preserves order |
| Data with nulls | Do not falsely declare `NONNULL`; clear null handling policy |
| Failing source | Propagates exception properly without swallowing errors and faking EOF |
| Resource-backed | Reader/cursor closed on both success and exception |
| Large source | Test allocations, throughput, GC, and `trySplit` balance |

Concrete verification steps for the numeric range example:

1. Create `new RangeOfInt(0,10)`.
2. Call `trySplit()`, verify the new prefix has `estimateSize()==5` and the original has `5`.
3. Traverse each part independently: prefix must give `[0,1,2,3,4]`, original `[5,6,7,8,9]`.
4. Concatenate **in encounter order** and compare with the original sequence; repeat across varied split points or multi-level splits.
5. Run sequential/parallel Streams and compare actual results, not just counts.
6. Test empty, single-element, odd-sized, and data boundary ranges to catch off-by-one bugs.

**Do not test parallelism by having two threads concurrently invoke tryAdvance on the same non-CONCURRENT Spliterator.** The standard model splits first and hands each child Spliterator to its own task. Distinguish **safety across separate branches** from **multiple threads concurrently mutating a single iterator/cursor object**.

### Testing erroneous SIZED declarations

If a Spliterator declares `SIZED` while `estimateSize()` is wrong, certain terminal operations may directly use the size metadata without traversing as you expect. Therefore tests should explicitly count how many times `tryAdvance` emits elements when necessary and compare against declared size; never rely solely on `stream.count()` as proof that every real element was traversed.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `spliteratorUnknownSize` and expecting an exact size | `getExactSizeIfKnown()` returns `-1` | Use a sized factory only when element count is exact |
| Setting `SIZED` when source only has a guess | Stream may optimize on wrong count | Omit flag, report `Long.MAX_VALUE` if unknown |
| Setting `SORTED` without satisfying `getComparator` | Contract violation when queried for comparator | Implement fully or omit flag |
| Setting `NONNULL` on a source that may emit null | Downstream optimizations/logic may rely on false promise | Omit flag or sanitize data upfront |
| `tryAdvance` invoking action twice then returning true | One call no longer corresponds to one element | Emit at most one element per successful call |
| `trySplit` returning two overlapping partitions | Duplicate records, wrong sums in parallel | Split into disjoint slices; test multiple sizes |
| `trySplit` dropping a gap | Missing elements in parallel | Verify union of branches against original source |
| `trySplit` returning the suffix when `ORDERED` | Ordered output can be wrong | Return prefix, keep remainder in original object |
| `trySplit` always returning null on large splittable sources | Misses work partitioning | Write balanced split or use built-in factory |
| Extending AbstractSpliterator assuming parallel is fast | Batch splitting incurs lookahead and allocation | Benchmark performance, consider index-splittable sources |
| Using `StreamSupport.stream(readerSpliterator)` without closing reader | File handle/connection leak | Use try-with-resources or clear close lifecycle |
| Freely sharing one mutable Iterator/cursor across threads | Races and unstable data | Single owner traverses source, separate Spliterators or proper synchronization |
| Reusing consumed Stream/Spliterator | No data, or `IllegalStateException` on Stream | Create fresh Stream/Spliterator from a reusable source |
| Reimplementing int range instead of `IntStream.range` unnecessarily | Extra code and bug risk | Prefer built-in API |

## 14. Choosing an approach for real-world situations

**Scenario A — Have an in-memory List or Set.** Use `collection.stream()` or `collection.parallelStream()`. No adapter needed unless extra constraints apply.

**Scenario B — Library API only returns an Iterator of unknown size.** Use `Spliterators.spliteratorUnknownSize(iterator, flags)` and `StreamSupport.stream(..., false)` first. Evaluate whether parallel genuinely helps since an iterator is single-directional.

**Scenario C — API provides an Iterator and verified remaining element count.** Use `Spliterators.spliterator(iterator, actualRemainingSize, flags)`. Never attach `SIZED` manually if the count is unreliable.

**Scenario D — Reading a file/socket line by line.** Use a reader with an explicit close strategy; you may extend `AbstractSpliterator` if custom emission is needed. If simply reading file lines via existing APIs, consider suitable high-level APIs rather than rolling your own Spliterator.

**Scenario E — Have many indexed blocks that split cheaply.** Consider implementing a custom `Spliterator` whose `trySplit` returns disjoint slices and accurate `estimateSize` if possible. Test empty/odd sizes, multi-level splits, and order.

**Scenario F — Standard int/long sequences.** Use `IntStream.range` / `LongStream.range` whenever possible. Examples like `RangeOfInt` are for learning principles or genuinely specialized rules.

## 15. Self-check knowledge

**Question 1.** How does `Spliterators.spliteratorUnknownSize(iterator, flags)` differ from `spliterator(iterator, size, flags)`?  
**Answer:** The first factory does not know exact size and strips `SIZED/SUBSIZED`; the second relies on an accurately supplied remaining element count and can report exact size to the framework.

**Question 2.** Why does `AbstractSpliterator` only require implementing `tryAdvance` for many problems?  
**Answer:** The base class already handles estimated size/characteristics and a batch-based `trySplit` strategy. Still, that alone does not guarantee fast parallel execution.

**Question 3.** Is it valid for `tryAdvance` to return `true` without calling the action?  
**Answer:** No. Returning true means exactly **one** element was delivered to the action; return false when exhausted without invoking the action.

**Question 4.** On an ordered source, which part must `trySplit` return?  
**Answer:** The prefix of untraversed elements; the original object keeps the remainder. This lets the framework preserve encounter order when combining results.

**Question 5.** Can you declare `SUBSIZED` when only the root Spliterator knows its exact size?  
**Answer:** No. You must guarantee that all child Spliterators across subsequent splits also satisfy `SIZED/SUBSIZED`.

**Question 6.** Does `StreamSupport.stream(spliterator, true)` close a Reader when processing finishes?  
**Answer:** Not automatically; manage the Reader via try-with-resources or an explicit close handler and Stream lifecycle.

**Question 7.** Should a source backed only by a sequential Iterator default to running in parallel?  
**Answer:** No. Splitting may require buffering and sequential pulling; use parallel only when benchmarks show gains on real workloads.

**Question 8.** Why didn't the custom numeric range sample declare `SORTED` even though numbers were ascending?  
**Answer:** The flag was unnecessary for the example's goal; declaring `SORTED` also requires fulfilling the `getComparator` contract. Declaring fewer accurate flags is safer than adding flags casually.

## Official documentation (APIs still used in modern JDKs)

- [Java SE 8 — Spliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterator.html): contract for `tryAdvance`, `trySplit`, `estimateSize`, `characteristics`, and bit meanings.
- [Java SE 8 — Spliterators](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterators.html): factories for arrays, iterators, collections, and adapters.
- [Java SE 8 — Spliterators.AbstractSpliterator](https://docs.oracle.com/javase/8/docs/api/java/util/Spliterators.AbstractSpliterator.html): base class with default splitting strategy.
- [Java SE 8 — StreamSupport](https://docs.oracle.com/javase/8/docs/api/java/util/stream/StreamSupport.html): creating Streams from Spliterators or suppliers.
- [Java SE 8 — java.util.stream](https://docs.oracle.com/en/java/javase/8/docs/api/java/util/stream/package-summary.html): non-interference, stateless behaviors, and parallel execution requirements.

**Conclusion:** `Spliterators` offers quick adapter solutions for standard sources; `AbstractSpliterator` helps build sequential sources without writing `trySplit`; and a full custom Spliterator shines when **genuinely good partitioning exists**. Correctness always precedes performance: declare only characteristics you can guarantee, emit each element once, preserve order when promised, close resources with the right lifecycle, and test both sequentially and in parallel.
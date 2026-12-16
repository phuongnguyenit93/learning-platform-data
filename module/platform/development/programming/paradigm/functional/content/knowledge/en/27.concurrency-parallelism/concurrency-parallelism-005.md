# Parallel Streams, Work Partitioning, and the Role of Spliterator

When an application needs to sum millions of records, transform a large set of objects, or classify data, the Java Stream API lets you turn a sequential pipeline into a **parallel** one using `parallelStream()` or `parallel()`. A one-line syntax change can look tempting: multiple CPU cores working together, so the result will be faster, right? **Not necessarily.**

Behind a Parallel Stream lies the problem of **splitting a data source into independently processable parts**, running tasks across execution threads, and **combining results with valid semantics**. `Spliterator` is the key interface helping the Stream framework traverse and **split a source**. If the source splits poorly, each step is too cheap, the combiner breaks associativity, or callbacks mutate shared state, parallelization can run slower or even produce wrong results.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its concepts connect functional purity, immutable data, higher-order functions, *fold/reduce*, *associativity*, and isolating side effects. Examples use Java 17 and above along with the standard JDK library. They clarify **semantic contracts**, without assuming every JDK version shares identical scheduling strategies or speeds.

**After this lesson**, you will be able to: distinguish concurrency and parallelism; describe how a parallel pipeline is split and merged; explain `Spliterator.trySplit`, `tryAdvance`, `estimateSize`, and characteristics; write your own `Spliterator.OfInt` for an integer range; select valid reductions/collectors; avoid race conditions; understand element ordering and short-circuiting; and evaluate when to use or avoid Parallel Streams.

> **Key Focus:** A Parallel Stream only has a chance to run efficiently when the **source is splittable**, **operations are sufficiently independent**, and **result combination obeys valid laws**. `Spliterator` assists partitioning; it **does not** automatically make every computation pure, every callback thread-safe, or speed always increase.

## 1. Concurrency, Parallelism, and the Purpose of Parallel Streams

**Concurrency** concerns organizing multiple tasks that can make progress during the same time span; tasks may interleave on one core or genuinely run across multiple cores.

**Parallelism** concerns multiple pieces of work actually executing at the exact same time, typically via multiple CPU cores or processing resources.

~~~text
Concurrency (may interleave):
Time       ---->
CPU #1     A1 | B1 | A2 | B2

Parallelism (may execute simultaneously):
Time       ---->
CPU #1     A1 | A2 | A3
CPU #2     B1 | B2 | B3
~~~

A Parallel Stream **requests** the Stream runtime to organize the pipeline in parallel. It is **not** a promise that every element runs on its own thread or that every machine achieves higher speed.

Example:

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

int sequential = numbers.stream()
        .mapToInt(n -> n * n)
        .sum();

int parallel = numbers.parallelStream()
        .mapToInt(n -> n * n)
        .sum();

System.out.println(sequential); // 91
System.out.println(parallel);   // 91
~~~

Both snippets express the same computation: squaring and summing. Small data like six numbers is **not** a scenario where parallel should be chosen by default; task assignment and merging overhead can exceed the actual work.

## 2. `stream()`, `parallelStream()`, `parallel()`, and `sequential()`

Three common ways to express execution mode:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> numbers = List.of(1, 2, 3, 4);

Stream<Integer> a = numbers.stream();
Stream<Integer> b = numbers.parallelStream();
Stream<Integer> c = numbers.stream().parallel();

System.out.println(a.isParallel()); // false
System.out.println(b.isParallel()); // true
System.out.println(c.isParallel()); // true
~~~

`parallel()` switches the pipeline to parallel mode, whereas `sequential()` switches back to sequential:

~~~java
long count = numbers.parallelStream()
        .filter(n -> n > 1)
        .sequential()
        .count();
~~~

`isParallel()` reports the **Stream's current mode**, not active thread count or speed. Calling `parallel()` and `sequential()` **does not trigger a terminal operation on its own**.

A Stream still has a **one-shot** lifecycle. After `sum()`, `collect()`, `count()`, or another terminal operation, never reuse the same Stream object for a second terminal operation. To compare sequential/parallel, **create two fresh Streams from a re-readable source** rather than reusing one Stream instance.

~~~java
List<Integer> source = List.of(1, 2, 3, 4);

int x = source.stream().mapToInt(Integer::intValue).sum();
int y = source.parallelStream().mapToInt(Integer::intValue).sum();
~~~

In this example, `source` is an immutable `List` so multiple Streams can be opened; for one-shot I/O sources, re-reading the source is a separate design concern.

## 3. From One Pipeline to Multiple Tasks

In sequential mode, a `map → filter → reduce` pipeline generally pulls each element through stages as demanded by the terminal operation. In parallel mode, the Stream framework can **split the source** and spawn multiple subtasks.

~~~text
Source: [1, 2, 3, 4, 5, 6, 7, 8]
                   |
              split source
              /          \
     [1, 2, 3, 4]      [5, 6, 7, 8]
        /    \            /    \
     [1,2]  [3,4]      [5,6]  [7,8]
       |      |          |      |
    map/sum map/sum   map/sum map/sum
       |      |          |      |
       +--+---+          +--+---+
          |                 |
       combine           combine
          +--------+--------+
                   |
               final sum
~~~

Each task usually processes **a separate chunk of data**, and local results are combined. Actual structure does not always split in exact halves or create one task per element. Java may pick split thresholds based on source size and metadata.

Three key conditions:

1. **Splittable:** the source can produce independent chunks for multiple tasks to process.
2. **Independently processable:** callbacks do not depend on a shared mutable variable or implicit execution order.
3. **Combinable:** the combination operation is valid for whatever grouping the runtime chooses.

That is why declarative pipelines with pure callbacks typically parallelize correctly much more easily than loops with shared state mutations.

## 4. What Is Spliterator and Why Does It Exist?

`java.util.Spliterator<T>` combines two ideas:

- **Traversing** elements of a source, much like an iterator.
- **Splitting** the remaining source into parts that can be processed independently.

The name suggests *split + iterator*. It is not a list, thread, or executor; it is an interface for **traversing and partitioning a source** so the Stream runtime can organize work.

Core methods:

~~~java
// Core signature overview of java.util.Spliterator<T>:
boolean tryAdvance(
        java.util.function.Consumer<? super T> action
);

void forEachRemaining(
        java.util.function.Consumer<? super T> action
);

java.util.Spliterator<T> trySplit();

long estimateSize();

int characteristics();
~~~

Helper methods include `getExactSizeIfKnown()`, `hasCharacteristics(int)`, and `getComparator()` when the source declares `SORTED`.

| Method | Role |
| --- | --- |
| `tryAdvance(action)` | If an element remains, passes **one element** to action and returns `true`; otherwise `false` |
| `forEachRemaining(action)` | Feeds remaining elements to action per contract |
| `trySplit()` | Attempts to split off a portion of untraversed elements, returning a new Spliterator or `null` |
| `estimateSize()` | Estimates remaining element count; may be inexact if source is not `SIZED` |
| `characteristics()` | Exposes source characteristics so the runtime can plan safely |

`trySplit()` **does not create a thread**. It merely creates the possibility of two work chunks; the runtime decides whether to schedule them concurrently.

## 5. `tryAdvance`: Traversing Elements on Demand

A Spliterator can be obtained directly from a Collection:

~~~java
import java.util.List;
import java.util.Spliterator;

List<String> names = List.of("An", "Binh", "Chi");
Spliterator<String> cursor = names.spliterator();

boolean first = cursor.tryAdvance(
        value -> System.out.println("Received: " + value)
);

System.out.println(first); // true

cursor.forEachRemaining(System.out::println);
// Prints remaining elements from current position.
~~~

`tryAdvance` **advances the traversal state** of the Spliterator. Do not think of it as a non-advancing random read.

On an ordered source like `List`, this sequential example shows encounter order. On a source not declaring `ORDERED`, the API promises no specific order matching print order or arbitrary collection order.

`forEachRemaining` consumes the remaining elements; it **does not rewind the Spliterator to the beginning**. Like Streams, an advancing Spliterator **is not a resettable mechanism for re-reading**.

## 6. `trySplit`: Splitting Work Without Copying Every Element

Example manipulating a list's Spliterator directly:

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<Integer> right =
        List.of(10, 20, 30, 40, 50, 60, 70, 80)
                .spliterator();

Spliterator<Integer> left = right.trySplit();

if (left != null) {
    System.out.println("Prefix:");
    left.forEachRemaining(System.out::println);
}

System.out.println("Remainder:");
right.forEachRemaining(System.out::println);
~~~

On an ordered `List`, the Spliterator returned by `trySplit` represents a **prefix** of the untraversed elements, while the original Spliterator keeps the remainder. Exact counts on each side depend on the source's `trySplit` implementation; **do not assume a 50/50 split for every source**.

Diagram:

~~~text
Before split:
  right -> [10,20,30,40,50,60,70,80]

After split (illustrating one split):
  left  -> [10,20,30,40]
  right -> [50,60,70,80]
~~~

If `trySplit()` returns `null`, the source indicates it **cannot or does not wish to split further at that point**. The runtime can still traverse the rest sequentially.

**Do not use two split Spliterators to mutate the same source while traversing**, unless the source genuinely has a suitable concurrency contract. Splitting work does not make `ArrayList` safe against concurrent modification.

## 7. `estimateSize` and Scheduling Capability

`estimateSize()` gives the Stream framework information about **remaining data volume**. On sized sources, this value can update after splitting and traversal.

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<Integer> s =
        List.of(1, 2, 3, 4).spliterator();

System.out.println(s.estimateSize()); // 4

s.tryAdvance(n -> {});
System.out.println(s.estimateSize()); // 3
~~~

On a standard `List` with the `SIZED` characteristic, remaining size is known accurately per the source's stability contract. On other sources like generators or streaming connections, `estimateSize()` may be a rough estimate or `Long.MAX_VALUE` to indicate unknown size.

Size information helps the runtime decide **whether to split further** and can help terminal operations optimize allocation. However, it does not reveal total cost: two 100-element chunks can take vastly different times if one contains heavy work.

### Size Does Not Replace Performance Measurement

A source with huge known size \(N\) whose elements only add an integer can still run faster sequentially, because split/merge overhead outweighs multi-threading gains.

## 8. Characteristics: The Contract Advertised by Spliterator

`Spliterator` defines characteristic flags (*characteristics*) telling the runtime how to handle the source.

| Characteristic | What to Understand |
| --- | --- |
| `ORDERED` | Source has a defined *encounter order* |
| `DISTINCT` | Elements are non-duplicate under source equality contract |
| `SORTED` | Elements are sorted per a comparator or natural order |
| `SIZED` | Remaining size is accurately known per contract |
| `SUBSIZED` | The Spliterator and all Spliterators produced by splitting are `SIZED` |
| `NONNULL` | Source contains no `null` elements |
| `IMMUTABLE` | Spliterator source cannot be structurally modified in a way breaking traversal |
| `CONCURRENT` | Source is designed for concurrent modification per its contract |

Important notes:

- `ORDERED` is **element encounter order**, not a promise that callbacks on a parallel stream run sequentially.
- `SORTED` carries specific comparator rules; a Spliterator declaring `SORTED` must fulfill the `getComparator()` contract.
- `SIZED` does not mean "source is fixed in every sense" or "arbitrary mutation is allowed mid-traversal."
- `SUBSIZED` is stronger than `SIZED`: **every Spliterator produced by splitting** also knows its exact size.
- `IMMUTABLE` describes source structural stability, **not deep immutability of element objects**.
- `CONCURRENT` describes a source handling concurrent modification, **not that every callback and output container is thread-safe**.

Flags must **match actual source behavior**. If a custom Spliterator falsely declares `SIZED`, Stream optimizations can produce wrong results; if it falsely declares `SORTED`, the runtime might skip necessary sorting.

## 9. Inspecting a Spliterator's Characteristics

Example on a list:

~~~java
import java.util.List;
import java.util.Spliterator;

Spliterator<Integer> spliterator =
        List.of(5, 10, 15).spliterator();

System.out.println(
        spliterator.hasCharacteristics(Spliterator.ORDERED)
);

System.out.println(
        spliterator.hasCharacteristics(Spliterator.SIZED)
);

System.out.println(
        spliterator.getExactSizeIfKnown()
);
~~~

On this standard `List` source, `ORDERED` and `SIZED` apply, and `getExactSizeIfKnown()` returns `3`.

Practical note: `Stream.spliterator()` is also a **terminal operation** in the sense that it takes traversal ownership of the Stream. Do not call `toList()` on the **same Stream** after taking its Spliterator; if another operation is needed, create a new Stream from the Collection.

~~~java
var stream = List.of("a", "b").stream();
var cursor = stream.spliterator();

// Do not reuse stream.toList() here.
// You can use cursor to traverse per the Spliterator contract.
~~~

And never assume all Spliterators from all Collections share the same flag set: `List`, `HashSet`, `ConcurrentHashMap`, and other collections have different contracts.

## 10. Implementing `Spliterator.OfInt` for an Integer Range

To see clearly how source splitting works, let us implement `Spliterator.OfInt` representing integer range **`[startInclusive, endExclusive)`**. Each Spliterator owns an untraversed sub-range without storing all elements in an array.

**Complete, self-contained** Java 17 example:

~~~java
import java.util.Objects;
import java.util.Spliterator;
import java.util.function.IntConsumer;
import java.util.stream.IntStream;
import java.util.stream.StreamSupport;

public class RangeSplitDemo {

    static final class RangeSpliterator
            implements Spliterator.OfInt {

        private int next;
        private final int endExclusive;

        RangeSpliterator(
                int startInclusive,
                int endExclusive
        ) {
            if (startInclusive < 0
                    || endExclusive < startInclusive) {
                throw new IllegalArgumentException(
                        "Range must be non-negative and valid");
            }

            this.next = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public boolean tryAdvance(IntConsumer action) {
            Objects.requireNonNull(action);

            if (next >= endExclusive) {
                return false;
            }

            action.accept(next++);
            return true;
        }

        @Override
        public Spliterator.OfInt trySplit() {
            int remaining = endExclusive - next;
            if (remaining <= 1) {
                return null;
            }

            int mid = next + remaining / 2;

            // New Spliterator receives the untraversed prefix.
            Spliterator.OfInt prefix =
                    new RangeSpliterator(next, mid);

            // Current instance keeps the remainder.
            next = mid;
            return prefix;
        }

        @Override
        public long estimateSize() {
            return (long) endExclusive - next;
        }

        @Override
        public int characteristics() {
            return Spliterator.ORDERED
                    | Spliterator.SIZED
                    | Spliterator.SUBSIZED
                    | Spliterator.IMMUTABLE
                    | Spliterator.NONNULL
                    | Spliterator.DISTINCT;
        }
    }

    public static void main(String[] args) {
        Spliterator.OfInt cursor =
                new RangeSpliterator(0, 16);

        IntStream stream =
                StreamSupport.intStream(cursor, true);

        int sum = stream.sum();
        System.out.println(sum); // 120

        // Create a fresh source for another pipeline.
        int evenSquares = StreamSupport
                .intStream(new RangeSpliterator(0, 8), true)
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .sum();

        System.out.println(evenSquares); // 56
    }
}
~~~

`evenSquares` computes \(0^2+2^2+4^2+6^2=56\). The small dataset simply illustrates Stream integration, not a benchmark.

### Intentional Implementation Choices

- `next` is the traversal state of a **single Spliterator**.
- `endExclusive` is an invariant upper bound.
- `trySplit` creates a **non-overlapping prefix** and updates the original Spliterator to the remainder.
- `tryAdvance` supplies **one number** to `IntConsumer`.
- `estimateSize` calculates exact remaining count because bounds are known precisely.
- `SIZED` and `SUBSIZED` hold because **every segment after splitting** still knows its size.
- `ORDERED` holds because numbers traverse in increasing order.
- `IMMUTABLE` holds because the logical integer range cannot be structurally mutated externally.
- `DISTINCT` holds because each number in the range appears once.
- `NONNULL` holds because primitive `int` has no `null`.

The example **omits `SORTED`** even though the numbers increase monotonically. This avoids implementing `SORTED`'s `getComparator` contract; that flag is an optional optimization when properly implemented. Omitting a characteristic may be less optimal, whereas **falsely declaring one can break results**.

## 11. Why Must Splits Be Non-Overlapping, Lossless, and Ordered When ORDERED?

Given `[0,16)`, one `trySplit()` can produce:

~~~text
Before:
  current: [0,16)

After:
  prefix : [0, 8)
  current: [8,16)

Split further:
  [0,4) + [4,8) + [8,12) + [12,16)
~~~

We must uphold the **partition invariant**:

\[
\operatorname{elements}(S)
=
\operatorname{elements}(S_{\text{prefix}})
\mathbin{+\!\!+}
\operatorname{elements}(S_{\text{remainder}}),
\]

where \(+\!\!+\) is **sequence concatenation in encounter order** when `ORDERED` is declared. No element may be lost or counted twice due to splitting.

A buggy `trySplit` implementation might:

- Return prefix `[0,8)` yet **forget to update** the remaining range: `0..7` get processed twice.
- Update bounds off-by-one, skipping `7` or `8`.
- Return a trailing segment instead of a prefix while still declaring `ORDERED`, breaking merge order.
- Report a size inconsistent with remaining elements.
- Share cursors pointing to unsynchronized mutable state.

**A single Spliterator instance must not have `tryAdvance` called concurrently by multiple threads** like a concurrent queue. The normal strategy is **splitting first into independent regions**, after which each task uses its own piece. Safety comes from partitioning, not from locking a shared cursor on every read.

## 12. `StreamSupport`: Connecting a Custom Spliterator to Stream

`java.util.stream.StreamSupport` builds a Stream from a Spliterator:

~~~java
import java.util.Spliterator;
import java.util.stream.IntStream;
import java.util.stream.StreamSupport;

Spliterator.OfInt source =
        new RangeSplitDemo.RangeSpliterator(0, 100);

IntStream parallel =
        StreamSupport.intStream(source, true);

long total = parallel.asLongStream().sum();

System.out.println(total); // 4950
~~~

Parameter `true` requests parallel mode; `false` requests sequential. If the source cannot split effectively, setting the `parallel` flag **does not produce balanced parallel work**.

Besides taking a Spliterator directly, `StreamSupport` offers overloads taking a **Spliterator Supplier** and declared characteristics, giving control over when the source is acquired. This is useful for *late-binding* sources, provided the supplied flags **match the actual characteristics** of the Spliterator returned by the Supplier.

Do not write custom `StreamSupport` code when `IntStream.range`, `Collection.stream`, or another standard source already fits. For integer sequences, `IntStream.range(0, 100)` is simpler and usually better optimized than rolling your own Spliterator.

## 13. Fork/Join and Execution Threads: What Is Known vs. What Is Not Promised

Parallel Stream implementations typically use a **fork/join** mechanism: a large task splits into subtasks, workers execute them, and results combine. In common OpenJDK builds, many parallel pipelines default to workers from `ForkJoinPool.commonPool()`, sometimes with the calling thread also participating.

However, **never base business logic on**:

- An exact fixed number of threads.
- Each element running on its own thread.
- A data chunk always being assigned to the same worker.
- A specific `System.out.println` order inside callbacks.
- Tweaking the default pool always improving performance.
- Every JDK/implementation using the exact same assignment strategy.

An experiment observing thread names:

~~~java
import java.util.stream.IntStream;

IntStream.range(0, 12)
        .parallel()
        .map(n -> {
            System.out.println(
                    Thread.currentThread().getName() + ": " + n
            );
            return n * n;
        })
        .sum();
~~~

Multiple threads may appear on some runs, yet depending on small sources, JVM, and environment, do not expect exact worker counts or log order. This snippet is **for observation only**, not a guaranteed scheduling API.

**Caution:** if callbacks block for long durations on HTTP or databases, using parallel streams can occupy pool workers. For blocking I/O requiring reliability, consider an explicitly managed executor or suitable async model; do not assume parallel streams are a general scheduler for every kind of task.

## 14. Encounter Order Differs From Callback Execution Order

A `List` has **encounter order**. A Parallel Stream can process elements in any chronological order, yet certain terminal operations still return results in encounter order.

~~~java
import java.util.List;

List<Integer> doubled = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(doubled); // [2, 4, 6, 8]
~~~

`toList()` on an ordered source preserves encounter order by contract. **This does not force `map` calls to execute chronologically from 1 to 4.**

Compare two terminal operations:

~~~java
List.of("A", "B", "C", "D")
        .parallelStream()
        .forEach(System.out::print);

// Print order is not guaranteed.

List.of("A", "B", "C", "D")
        .parallelStream()
        .forEachOrdered(System.out::print);

// Preserves order A, B, C, D of the ordered source.
~~~

`forEachOrdered` enforces order on the **terminal action**, which can limit parallel gains or add coordination cost. It **does not** mean all preceding intermediate callbacks necessarily executed sequentially in order.

### `unordered()` Is Not a Shuffle Command

`unordered()` drops the requirement to maintain encounter order where possible, allowing certain operations more flexible implementations. It **does not create random order** and promises no speedup across every pipeline.

Use `unordered()` only when business logic genuinely needs no order, such as counting elements or summing with a valid combiner; never use it when order carries meaning like "the first three notifications chronologically."

## 15. `findFirst`, `findAny`, and Short-Circuiting in Parallel

A short-circuiting terminal operation can stop once sufficient information is found:

- `findFirst()`: picks the first element in encounter order when the source is ordered.
- `findAny()`: may pick **any** matching element.
- `anyMatch()`: suffices upon seeing one matching element.
- `allMatch()`: suffices upon seeing one non-matching element.
- `noneMatch()`: suffices upon seeing one matching element.

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.range(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findFirst();

System.out.println(first); // OptionalInt[7]
~~~

In an ordered stream, `findFirst` must honor order. Conversely:

~~~java
OptionalInt any = IntStream.range(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findAny();

// May be any multiple of 7 within the range.
~~~

**Short-circuiting does not mean "process only that exact count of elements."** In parallel mode, other tasks may already have started or processed additional elements before the stopping result is observed. Hence, never place irreversible side effects like charging payments or sending emails inside `map` relying on `findAny`/`anyMatch` to limit execution to one action.

## 16. `limit`, `skip`, `distinct`, `sorted`, and Parallel Barriers

Some operations parallelize more easily than others.

| Operation | Characteristics | Performance Warning |
| --- | --- | --- |
| Pure `map` | Independent per-element mapping | Usually easy to split |
| Pure `filter` | Independent element selection | Result count no longer fixed by source size |
| `mapToLong(...).sum()` | Map and reduce by sum | Fits partitioning and merging well |
| `distinct()` | Must deduplicate across the whole stream | Can cost memory/synchronization, especially when ordered |
| `sorted()` | Must organize data by comparison order | May require buffering, sorting, and coordination |
| `limit(n)` on ordered stream | Must pick **first n elements** | Can be costly in parallel when preserving order |
| `skip(n)` on ordered stream | Drops exact prefix | Can incur coordination overhead |
| `takeWhile` on ordered stream | Picks prefix matching predicate | Can restrict parallel freedom |

Example of two pipelines with **different meanings**:

~~~java
import java.util.List;

List<Integer> a = List.of(8, 3, 9, 1).parallelStream()
        .sorted()
        .limit(2)
        .toList(); // [1, 3]

List<Integer> b = List.of(8, 3, 9, 1).parallelStream()
        .limit(2)
        .sorted()
        .toList(); // [3, 8]
~~~

Swapping stage positions is not just a speed optimization; it can **change results**. Pipeline rewrites must preserve semantic laws.

With ordered sources and a large `limit`, consider sequential mode if ordering overhead exceeds threading gains. If business logic does not require order, `unordered()` can expand optimization room, provided consequences on selected values are clearly understood.

## 17. Parallel Reduction Needs Associativity

In mathematics and functional programming, operation \(\oplus\) is **associative** when:

\[
(a\oplus b)\oplus c
=
a\oplus(b\oplus c).
\]

Because Parallel Streams can split data and merge results in various ways, a `reduce` operation must satisfy conditions such as a valid **identity** and **associativity**.

Small integer sum example:

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4)
        .parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

`0` is the additive identity:

\[
0+x=x=x+0.
\]

Integer addition in ordinary arithmetic is associative. In Java `int`, addition uses fixed modular arithmetic so wraparound semantics apply; however, **overflow may be invalid for business logic**. If overflow detection or larger ranges are needed, pick an appropriate numeric domain/check strategy.

### Counterexample: Subtraction Is Not Associative

~~~java
int result = List.of(10, 3, 2)
        .parallelStream()
        .reduce(0, (a, b) -> a - b);

// DO NOT interpret this as "10 - 3 - 2".
// Subtraction lacks the associativity needed for parallel reduce.
~~~

Because:

\[
(10-3)-2=5,\qquad 10-(3-2)=9,
\]

different groupings yield different answers. Even `0` is not a **two-sided identity** for subtraction (\(x-0=x\), yet \(0-x\neq x\)).

**Never use parallel `reduce` when the combiner depends on grouping order**, such as subtraction, division, or string concatenation assuming an unpromised order.

## 18. Pure Data Reduction: Prefer Primitive Streams When Suitable

When processing large volumes of numeric values, `IntStream`, `LongStream`, and `DoubleStream` avoid unnecessary boxing/unboxing.

~~~java
import java.util.List;

record Invoice(long amountCents, boolean settled) {}

List<Invoice> invoices = List.of(
        new Invoice(50_000L, true),
        new Invoice(40_000L, false),
        new Invoice(70_000L, true)
);

long totalSettled = invoices.parallelStream()
        .filter(Invoice::settled)
        .mapToLong(Invoice::amountCents)
        .sum();

System.out.println(totalSettled); // 120000
~~~

This pattern works when `Invoice` holds immutable data, the source is not mutated during traversal, predicates have no side effects, and totals stay within `long` limits.

A pure calculation can be expressed via `mapToLong(...).sum()` instead of incrementing an external `long sum` inside `forEach`.

### Do Not Abuse `parallel()` for Small Datasets

The three-invoice example above uses parallel purely for syntax illustration. On small data, there is usually insufficient work to offset partitioning, scheduling, and merging overhead.

## 19. Floating-Point: Seemingly Associative Operations Differ in Machine Arithmetic

For `double`, floating-point addition is **not strictly associative** due to rounding:

\[
(a+b)+c \neq a+(b+c)
\]

for certain values `a,b,c`.

Example:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Since Parallel Streams can group additions differently, `DoubleStream.sum()` can show minor arithmetic differences compared to a specific sequential summation order. Java may apply error-compensated summation in some reductions, yet **a parallel float sum must never be treated as an exact algebraic operation**.

When business logic demands exact financial calculation, use integer currency units, `BigDecimal`, or a clearly defined arithmetic strategy. When testing floats, account for tolerance and stability across merge orders.

## 20. `collect` and the Role of Accumulator/Combiner

A parallel reduction does more than apply a function to elements; it also merges **local results**.

For `Collector<T,A,R>`, key components are:

- **Supplier:** creates a fresh accumulator.
- **Accumulator:** folds an element into an accumulator.
- **Combiner:** merges two accumulators.
- **Finisher:** converts accumulated state into the final result if needed.
- **Characteristics:** describes traits like `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`.

Standard collector example:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> squares = List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * n)
        .collect(Collectors.toList());

System.out.println(squares); // [1, 4, 9, 16]
~~~

Callers do not need to create a shared `ArrayList` or lock every addition. The framework can use local accumulators and combiners per the Collector contract.

**Do not infer that `Collectors.toList()` always creates an `ArrayList` or returns a mutable list.** The API promises neither the implementation class nor mutability. `Stream.toList()` (Java 16+) returns a list unmodifiable through the API.

### Custom Collector: Combining Is Part of the Contract

Example collecting integers into a list:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<Integer, List<Integer>, List<Integer>> toList =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );

List<Integer> output = List.of(1, 2, 3, 4)
        .parallelStream()
        .collect(toList);

System.out.println(output); // [1, 2, 3, 4]
~~~

This illustrates that **the combiner must never omit right-side data**. It lacks the `CONCURRENT` characteristic: the framework must manage local accumulators properly during parallel execution.

Arbitrarily adding `Collector.Characteristics.CONCURRENT` while the accumulator uses an unthread-safe `ArrayList` can corrupt execution if the framework accumulates concurrently into **one shared container**. Characteristics are **behavioral promises**, not "go faster" flags.

## 21. Common Bug: Mutating a Shared List Inside `forEach`

A very common counterexample:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> result = new ArrayList<>();

List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .forEach(n -> result.add(n * n));

// UNSAFE: ArrayList does not support unsynchronized
// concurrent adds into a single instance.
~~~

Results can have wrong counts, dropped elements, or hard-to-reproduce errors depending on runtime conditions. On small datasets, the program **might pass by luck**, which does not make the design safe.

Appropriate approach:

~~~java
List<Integer> result = List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .map(n -> n * n)
        .toList();

System.out.println(result); // [1, 4, 9, 16, 25, 36]
~~~

The strength is not just "the list is locked properly," but that **mapping logic requires no shared state at the call site**.

### AtomicInteger Does Not Make Semantics Pure

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> counter.incrementAndGet())
        .toList();
~~~

Each increment on `AtomicInteger` is atomic, yet **the value attached to each element depends on execution schedule**. Output positions can receive different counts across runs. Atomicity of an update **is not** determinism or purity.

To assign sequence numbers by encounter order, use an indexed source like `IntStream.range(0, size)` and map indices to data; never generate indices via side effects on a shared counter.

## 22. `reduce` With a Mutable Accumulator Is a Trap

Wrong example:

~~~java
// UNSAFE / VIOLATES REDUCTION CONTRACT:
//
// List<Integer> items = List.of(1, 2, 3, 4);
// List<Integer> output = items.parallelStream().reduce(
//     new ArrayList<Integer>(),
//     (acc, n) -> {
//         acc.add(n);
//         return acc;
//     },
//     (left, right) -> {
//         left.addAll(right);
//         return left;
//     }
// );
~~~

In `reduce(identity, accumulator, combiner)`, `identity` is treated as an **identity value** for combination. If it is a shared mutable container mutated directly by the accumulator, tasks interfere with each other and violate identity/associativity contracts.

To collect into a mutable object, use `collect` with a supplier creating separate containers, an accumulator, and a combiner:

~~~java
List<Integer> output = List.of(1, 2, 3, 4)
        .parallelStream()
        .collect(
                ArrayList::new,
                List::add,
                List::addAll
        );
~~~

This is the three-argument `Stream.collect` overload. It lets the framework create separate accumulators and merge them per contract without callers synchronizing a shared list.

**Rule:** use `reduce` for pure value combinations with valid identities; use `collect` when accumulating mutable state inside framework-managed containers.

## 23. Which Sources Usually Parallelize Favorably?

Source splittability greatly affects performance.

| Source | General Splittability | Notes |
| --- | --- | --- |
| Array / `ArrayList` | Usually good | Indexed/chunk access and known size |
| `IntStream.range` / `LongStream.range` | Usually good | Known integer range, avoids boxing |
| `HashSet` | Splittable | Encounter order not guaranteed |
| `LinkedList` | Can balance poorly by index | Lacks O(1) random access; check actual Spliterator |
| Stream from infinite generator | Source-dependent | Not all sources have useful sizes/split points |
| Lines from `Files.lines` | Depends on charset/file/traversal | I/O and resource closing can dominate cost |
| Unsized custom Iterator | Often hard to balance | May need buffering or a custom Spliterator |

This is a **general assessment**, not a performance verdict across all JDKs. A Spliterator with good `trySplit()` and accurate flags helps the framework schedule well, yet **does not convert blocking I/O into pure CPU computation**.

`Files.lines` holds resources requiring closure:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countMatches(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines.parallel()
                .filter(line -> line.contains("ERROR"))
                .count();
    }
}
~~~

This illustrates syntax and `try-with-resources` responsibility, **not a claim that `parallel()` reads files faster**. For many I/O sources, bottlenecks may be disk speed, decoding, network, file descriptors, or splittability. Choose parallel only after measuring on real data.

## 24. Performance Measurement: Split, Schedule, and Merge Costs

A simple mental model:

\[
T_{\text{parallel}}
\approx
T_{\text{split}}+
T_{\text{schedule}}+
T_{\text{work}}+
T_{\text{combine}}+
T_{\text{coordination}}.
\]

If per-element work is tiny, splitting/scheduling/combining can dominate. If work is heavy and independent, distributing across cores can pay off.

Suppose a fraction \(p\) of work can parallelize and \(1-p\) remains strictly sequential. An ideal **Amdahl's Law** bound on speedup across \(k\) processors is:

\[
S(k)\le
\frac{1}{(1-p)+p/k}.
\]

This is an upper-bound model, **not an exact speed predictor** for Java Streams. It excludes splitting overhead, locks, GC, memory bandwidth, load imbalance, or contention with other tasks.

### Preliminary Comparison Experiment

~~~java
import java.util.stream.LongStream;

static long computeSequential(long n) {
    return LongStream.range(0, n)
            .map(x -> x % 1000)
            .sum();
}

static long computeParallel(long n) {
    return LongStream.range(0, n)
            .parallel()
            .map(x -> x % 1000)
            .sum();
}
~~~

Both functions can help **form measurement hypotheses**; never run once and conclude fast/slow. The JVM has JIT, machine optimizations, warmup, GC, load variance, and cache effects.

For more reliable benchmarking:

1. Use **JMH** or an appropriate method with warmup and multiple iterations.
2. Measure on production-like data, sizes, and CPU core configurations.
3. Verify **results match per contract**, without altering semantics just for speed.
4. Measure throughput, latency, and p95/p99 distributions if business SLAs care.
5. Monitor CPU, GC, memory allocation, blocking, and common pool contention.
6. Check impact on **other concurrent requests**, not just an isolated computation.
7. Compare against plain loops and optimized sequential algorithms before choosing parallel.

**Speed on one isolated computation does not mean better overall system throughput.** A single parallel stream can steal workers from other requests.

## 25. When Is Parallel Stream the Wrong Tool?

Cases requiring alternative tools:

- **High-latency blocking I/O:** HTTP, databases, remote files; require explicit concurrency caps, timeouts, retries, and bulkheads.
- **Complex stateful tasks:** each step depends sequentially on prior results.
- **Exactly-once obligations:** sending emails, charging payments, transfers, audit writes; require transactions or idempotency.
- **Executor control needed:** worker caps, priorities, backpressure, resource quotas.
- **Unsplittable sources:** linear hardware cursors or streaming protocols.
- **Tiny tasks:** overhead exceeds compute cost.
- **Strict output ordering required:** `forEachOrdered` can nullify parallel speedups.

Alternatives:

| Need | Tool to Consider |
| --- | --- |
| Small, cheap data transformations | Sequential Stream or loop |
| Heavy CPU, many independent parts | Parallel Stream or explicit task-splitting executor |
| Many I/O calls with concurrency limit | Managed executor, `CompletableFuture`, virtual threads depending on environment |
| Async pipelines needing backpressure | Appropriate reactive/queue model |
| Durable state and transactions | Application service + repository/transaction/outbox |
| Chunked batch processing with checkpoints | Job runner with chunking and dedicated retry management |

`CompletableFuture` or virtual threads likewise **do not turn side-effecting callbacks pure**. They address execution organization, while business decisions and consistency still require separate design.

## 26. Testing Parallel Streams: Verify Results and Invariants

For pure transformations, tests should focus on **outputs** and **schedule-independent properties**, not thread names or log order.

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> input = IntStream.range(0, 1000)
        .boxed()
        .toList();

long sequential = input.stream()
        .filter(n -> n % 3 == 0)
        .mapToLong(n -> (long) n * n)
        .sum();

long parallel = input.parallelStream()
        .filter(n -> n % 3 == 0)
        .mapToLong(n -> (long) n * n)
        .sum();

assert sequential == parallel;
~~~

With non-overflowing data and proper `long` addition, both pipelines share the same semantics. With `double`, float tests must consider tolerance and different merge orders.

### Testing a Custom Spliterator

For `RangeSpliterator` in section 10, verify:

1. Empty range `[5,5)` returns `false` immediately and has size `0`.
2. Single-element range `[5,6)` cannot split further and yields only `5`.
3. Multi-element ranges have **accurate total size** after `trySplit`.
4. Traversing `prefix` then `remainder` yields the **complete original sequence in order**.
5. Repeated splits neither drop nor duplicate numbers.
6. `estimateSize` decreases accurately after `tryAdvance`.
7. `StreamSupport` sequential and parallel runs yield identical values under valid reductions.
8. Declared flags can be proven from the implementation.

Size-checking example:

~~~java
import java.util.Spliterator;

Spliterator.OfInt rest =
        new RangeSplitDemo.RangeSpliterator(0, 16);

Spliterator.OfInt prefix = rest.trySplit();

assert prefix != null;
assert prefix.estimateSize() + rest.estimateSize() == 16;
assert prefix.hasCharacteristics(Spliterator.SIZED);
assert rest.hasCharacteristics(Spliterator.SUBSIZED);
~~~

In production tests, use JUnit; Java `assert` requires `-ea`. For a Spliterator, include both unit tests on `trySplit` and integration tests via `StreamSupport`.

## 27. Common Mistakes

| Misunderstanding | Accurate Understanding |
| --- | --- |
| "Calling `parallel()` creates one thread per element." | Runtime assigns work chunks; worker counts and schedules are not fixed |
| "Spliterator executes in parallel." | Spliterator provides **source traversal and splitting**; the runtime schedules |
| "`trySplit` always splits exactly in half." | Split strategy and ratio depend on the source |
| "`SIZED` means the source is immutable." | It states contract size; does not guarantee deep immutability |
| "`CONCURRENT` makes every lambda thread-safe." | Only describes the source characteristic, not callbacks or outputs |
| "`ORDERED` means callbacks must run in order." | Encounter order differs from execution time; `forEach` can reorder |
| "`forEachOrdered` makes the entire pipeline sequential." | It enforces order on the terminal action, potentially costing coordination |
| "`findAny` always picks the first element." | No; use `findFirst` when source order matters |
| "`limit(10)` guarantees only 10 callbacks run." | Parallel/short-circuiting may evaluate extra elements or stages |
| "Parallel streams make shared `ArrayList.add` safe." | No; shared mutable state causes races |
| "AtomicInteger makes all computations deterministic." | Atomicity does not fix schedule-dependent element assignments |
| "`reduce` can use a shared mutable list as identity." | Violates contract; use `collect` |
| "A combiner is allowed to drop local results." | It must merge with valid semantics |
| "Adding `CONCURRENT` to a Collector is a harmless optimization." | Wrong characteristics cause races and corrupted results |
| "Subtraction or division works normally in parallel reduce." | They lack required identity/associativity laws |
| "`double` sums are bit-for-bit identical across merge orders." | Floating-point rounding can cause differences |
| "`parallelStream` is always faster than `stream`." | Overhead and source traits can make it slower |
| "Reading `Files.lines` in parallel auto-closes the file." | Requires `try-with-resources` for I/O resource management |
| "One benchmark suffices to pick an architecture." | Needs warmup, multiple runs, and real load |

## 28. Decision Process for Using Parallel Streams

When evaluating a pipeline for optimization, answer in order:

1. **Is there already a correct sequential calculation?** Define expected results, required ordering, edge cases, and numeric domain.
2. **Are callbacks pure, stateless, and non-interfering with mutated sources?** If not, refactor first.
3. **Does the source Spliterator split well and report size cleanly?** Check the actual source, do not guess from type names.
4. **Is computational volume substantial enough?** If each element is just a couple of cheap ops, parallel may not pay off.
5. **Does the reduction have valid identity and combiner?** Check associativity, especially on complex transformations.
6. **Is encounter order required?** `findFirst`, `limit`, `distinct`, `sorted` can increase cost.
7. **Is there I/O or blocking?** If so, manage concurrency limits and resources explicitly; another tool may fit better.
8. **Does the Collector declare accurate characteristics?** Never slap `CONCURRENT` on just for speed.
9. **Have speeds been measured on real workloads and configs?** Compare against sequential and optimized loops.
10. **Have system-level impacts been checked?** Concurrent requests, CPU, pool contention, and tail latency all matter.

Parallel Stream is a way to **express bounded parallelism**, not a substitute for algorithmic analysis and performance measurement.

## 29. Practice Exercises

**Exercise 1 — concurrency and parallelism.** Explain both concepts using one CPU alternating between two tasks and two CPUs executing two parts simultaneously. What does `parallelStream()` ask of the runtime?

**Exercise 2 — source and terminal.** Given `List.of(1,2,3,4)`, write two pipelines computing the sum of squares with `stream()` and `parallelStream()`; why cannot one Stream instance be reused after `sum()`?

**Exercise 3 — Spliterator contract.** State the roles of `tryAdvance`, `trySplit`, `estimateSize`, and `characteristics`. Why does `trySplit()` not create a thread itself?

**Exercise 4 — range partitioning.** A `RangeSpliterator(0,16)` calls `trySplit()` and splits evenly. Which segment is the prefix, and which is the remainder? What invariants must hold after splitting?

**Exercise 5 — characteristic flags.** Explain the differences between `SIZED` and `SUBSIZED`, `ORDERED` and `SORTED`, `IMMUTABLE` and `CONCURRENT`. Why not declare flags just to "optimize"?

**Exercise 6 — implementing trySplit.** Write `trySplit` for a Spliterator traversing integer range `[start,end)`. Which variable must be updated to avoid processing elements twice?

**Exercise 7 — result order.** Predict the result of `List.of(1,2,3).parallelStream().map(n->n*2).toList()`. Can you predict the order of `System.out.println` inside `map`?

**Exercise 8 — forEach and forEachOrdered.** When is `forEachOrdered` needed? Why can it reduce speed compared to `forEach`?

**Exercise 9 — findAny and findFirst.** Over `1..100`, filter multiples of 7. What must `findFirst` return for an ordered source? What can `findAny` return in parallel?

**Exercise 10 — associativity.** Demonstrate `reduce(0, Integer::sum)` works with addition on a small example; give a counterexample for `reduce(0, (a,b)->a-b)`.

**Exercise 11 — shared mutable state.** Why is calling `ArrayList.add` on the same list from `parallelStream().forEach` unsafe? Rewrite using `map(...).toList()`.

**Exercise 12 — collector and combiner.** Describe supplier, accumulator, combiner, and finisher. Why must `CONCURRENT` not be attached to a collector using a shared mutable `ArrayList` when the accumulator is unsafe?

**Exercise 13 — floating point.** Use `1e16`, `-1e16`, `1.0` to prove grouping addition can change results. What does this imply when testing parallel `DoubleStream.sum()`?

**Exercise 14 — custom Spliterator.** For `RangeSpliterator`, write tests checking total size after split and checking that no elements are lost or duplicated. Why is checking only the sum insufficient?

**Exercise 15 — I/O source.** Should `Files.lines(path).parallel().filter(...).count()` be used by default to speed up file reading? What resources must be managed and what should be measured?

**Exercise 16 — architecture choice.** A system must send 10,000 emails via an API with rate limits, timeouts, and retries. Should `parallelStream().forEach(sendEmail)` be the primary solution? Propose a better mechanism.

**Exercise 17 — optimizing order.** Compare `sorted().limit(2)` with `limit(2).sorted()` on `[8,3,9,1]`. Why cannot they be swapped to save cost if business logic needs the two smallest numbers across the whole source?

**Exercise 18 — benchmark plan.** Create a measurement plan for `LongStream.range(...).map(...).sum()`: including sequential baseline, warmup, multiple runs, JMH, CPU/GC monitoring, and result verification. Which metrics matter besides single-request time?

### Reference Hints

1. Concurrency can interleave; parallelism executes genuinely simultaneously; Parallel Stream requests parallel splitting and execution.
2. Create two fresh Streams from `List`; Streams are one-shot.
3. `tryAdvance` traverses, `trySplit` splits work, `estimateSize` estimates size, `characteristics` advertises source contracts; runtime manages threads.
4. E.g., `[0,8)` and `[8,16)`; no losses, no duplicates, and prefix order preserved.
5. `SUBSIZED` ensures split parts are also `SIZED`; `SORTED` is stronger than encounter order; `CONCURRENT` differs from `IMMUTABLE`; lying breaks results.
6. Return prefix `[start,mid)`, update current to `[mid,end)`.
7. `[2,4,6]`; callback order can vary.
8. When terminal actions need encounter order; coordination overhead can be high.
9. `findFirst` returns `7`; `findAny` can pick another multiple of 7.
10. `0` is additive identity; subtraction lacks associativity/two-sided identity.
11. `ArrayList` is not thread-safe; use pure `map` and an appropriate collector/terminal.
12. Supplier builds accumulator, accumulator adds elements, combiner merges, finisher produces result; `CONCURRENT` is a safety promise that cannot be faked.
13. Outputs `1.0` and `0.0`; clear tolerance/arithmetic policies are required.
14. Correct total count alone misses cases where one number repeats and another is dropped; verify sequence and occurrence counts.
15. Not faster by default; use `try-with-resources`, measure I/O, CPU, memory, and split behavior.
16. Use a queue/executor with concurrency caps, retries, idempotency, and rate limiting.
17. `[1,3]` differs from `[3,8]`; swapping changes semantics.
18. Measure multi-run on real workloads, verify correctness and impact on throughput/tail latency.

---

**Key Takeaway:** **Parallel Stream** is a mechanism to execute a pipeline across chunks of work that can run in parallel. **`Spliterator`** provides traversal, source splitting, and characteristics helping the runtime schedule work; it does not directly spawn threads, promise balanced splits, or substitute for callback safety. When parallelizing, keep **transformations free of shared state**, use **associative reductions/collectors**, understand the difference between **encounter order and execution order**, and evaluate real split/merge costs. Choose parallel streams after verifying sequential correctness and measuring; never use them as the default tool for blocking I/O, transactions, or exactly-once side effects.

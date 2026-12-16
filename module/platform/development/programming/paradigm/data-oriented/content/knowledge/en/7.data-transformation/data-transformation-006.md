# Accumulating Results with Reduce, Fold, and Collectors

When processing data, many computations share the same shape: **traverse a collection of elements, update an in-progress result, and return the final value**. Summing study time, counting completed lessons, finding a maximum value, grouping events by course, and building a report are all examples of *accumulation* (aggregation/reduction).

In **Data Oriented Programming (DOP)**, accumulation is expressed through input data contracts, combination rules, and output results. Rather than placing report-calculation methods inside each event object, we write transformation functions that accept records and produce summary values. This reduces shared mutable state, simplifies correctness testing, and provides a basis for evaluating performance by size, memory layout, and data access patterns.

This lesson belongs to the **Data Transformation** chapter and clarifies three groups of tools:

- **`reduce`:** combines multiple elements into one result using an operation with clear rules.
- **`fold`:** traverses from left or right with an initial value, able to accumulate into a different result type.
- **Collectors (`Collector`):** encapsulate creating a temporary result container, accepting each element, combining partial containers, and finishing the output.

Primary examples use **Java 17**. The principles of associativity, immutability, and batching apply across many languages as well.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize when a problem can be solved by accumulating over a dataset.
2. Distinguish `reduce` with and without an identity value, `foldLeft`, `foldRight`, and `collect`.
3. Explain *identity* and *associativity*, and why they determine correctness under parallel processing.
4. Use the Stream API to sum, count, find extrema, and group data.
5. Build custom `Collector`s using **local** mutable state and publish outputs with clear contracts.
6. Identify bugs caused by side effects, floating-point addition, overflow, missing order, or broken combiners.
7. Choose among loops, `reduce`, `fold`, and `Collector` based on readability, business requirements, and real runtime cost.

## 2. Running Example: Learning Event Report

Suppose a system collects learning sessions:

| learnerId | courseId | secondsSpent | outcome |
| --- | --- | ---: | --- |
| U01 | JAVA | 60 | STARTED |
| U02 | JAVA | 90 | COMPLETED |
| U03 | SQL | 120 | COMPLETED |
| U01 | JAVA | 30 | COMPLETED |

We want to answer:

- What is the total study time across all events?
- How many `COMPLETED` sessions occurred?
- How many total seconds and completed sessions does each course have?
- If the data is a large stream or split into batches, how can per-batch results be combined?

First, model the record with explicit types and validity checks:

~~~java
import java.util.Objects;

enum Outcome {
    STARTED, COMPLETED
}

record LearningEvent(
        String learnerId,
        String courseId,
        long secondsSpent,
        Outcome outcome
) {
    LearningEvent {
        learnerId = Objects.requireNonNull(
                learnerId, "learnerId"
        ).strip();
        courseId = Objects.requireNonNull(
                courseId, "courseId"
        ).strip();
        Objects.requireNonNull(outcome, "outcome");

        if (learnerId.isEmpty() || courseId.isEmpty()) {
            throw new IllegalArgumentException("ID cannot be empty");
        }
        if (secondsSpent < 0) {
            throw new IllegalArgumentException("Time cannot be negative");
        }
    }
}
~~~

An immutable record lets accumulation functions safely read validated fields **within this contract's scope**. The record itself does not verify whether a course exists in a database or whether an event is duplicated in storage; cross-record constraints belong at another boundary.

## 3. From Loops to `reduce`

The familiar way to sum study seconds is with an accumulator variable inside a loop:

~~~java
long total = 0L;

for (LearningEvent event : events) {
    total = Math.addExact(total, event.secondsSpent());
}
~~~

At each step, the program applies one rule:

~~~text
accumulator_next = accumulator_current + current.secondsSpent

Initial: 0
Record 1: 0 + 60         = 60
Record 2: 60 + 90        = 150
Record 3: 150 + 120      = 270
Record 4: 270 + 30       = 300
~~~

`Math.addExact` detects `long` overflow via an exception rather than silently wrapping around. Since `secondsSpent` is checked to be non-negative, the running sum increases monotonically, so detecting overflow also signals a violation of numeric expectations.

The same operation can be expressed with a **primitive stream**:

~~~java
long total = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .reduce(0L, Math::addExact);

System.out.println(total); // 300
~~~

In this example:

- `mapToLong` extracts the numeric field without requiring an intermediate boxed list.
- `0L` is the **identity**: adding 0 leaves the result unchanged.
- `Math::addExact` is the rule combining two `long` values while checking for overflow.
- `reduce` returns a final `long`, exposing no shared mutable variable externally.

For small datasets, either a loop or `reduce` is reasonable. Choose based on clarity of intent and actual measurements, not because one syntax is inherently faster.

### 3.1. What Is `reduce` Conceptually?

Given elements `[x1, x2, ..., xn]`, initial value `e`, and combining operation `⊕`, sequential accumulation looks like:

~~~text
acc0 = e
acc1 = acc0 ⊕ x1
acc2 = acc1 ⊕ x2
...
accn = acc(n-1) ⊕ xn
~~~

Example sum:

~~~text
e = 0
⊕ = addition
reduce([60, 90, 120, 30]) = 300
~~~

However, **`Stream.reduce` in Java has a stronger contract than an arbitrary sequential loop**: the combining function must allow the runtime to split data into chunks and merge partial results correctly.

## 4. Identity and Associativity: Conditions for Reliable Reduction

Two foundational properties are:

**Identity element.** For every valid value `x`:

~~~text
e ⊕ x = x
x ⊕ e = x
~~~

**Associativity.** For all valid `a`, `b`, `c`:

~~~text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
~~~

Typical examples:

| Operation | Identity | Associative? | Notes |
| --- | --- | --- | --- |
| Integer addition within valid range | `0` | Yes | Needs an overflow-handling strategy |
| Integer multiplication within valid range | `1` | Yes | Can overflow |
| Maximum over integers | Minimum value of domain, if defined | Yes | Can use `Optional` instead of picking a sentinel |
| String concatenation | Empty string | Yes | Element order still affects output |
| Subtraction | No two-sided identity for all numbers | No | Unsuited for general `Stream.reduce` requirements |
| Division | No general two-sided identity | No | Grouping order changes the result |
| Machine `double` addition | `0.0` intuitively | **Not strictly** | Rounding means regrouping can change the result |

Associativity **does not mean commutativity**. String concatenation is associative: `("a" + "b") + "c"` equals `"a" + ("b" + "c")`, yet `"ab"` does not equal `"ba"`. When business ordering matters, preserve encounter order or define ordering explicitly.

### 4.1. Why Does Associativity Matter for Batch Splitting?

Suppose the study durations are split into two parts:

~~~text
Batch A: [60, 90]       -> sum A = 150
Batch B: [120, 30]      -> sum B = 150

Combine(150, 150)       -> 300
~~~

If `⊕` is associative and `e` is the identity, the combined sum matches sequential traversal. Thus the system can reduce each batch separately and merge partial results.

~~~mermaid
flowchart TD
    A["60, 90, 120, 30"] --> B["Batch 1: 60, 90"]
    A --> C["Batch 2: 120, 30"]
    B --> D["Reduce: 150"]
    C --> E["Reduce: 150"]
    D --> F["Combine: 300"]
    E --> F
~~~

By contrast, with subtraction:

~~~text
((10 - 3) - 2) = 5
10 - (3 - 2)   = 9
~~~

The result depends on grouping, so chunks cannot be merged freely. `Stream.reduce` requires an associative combiner; do not use parallel `reduce` with subtraction trying to force left-to-right loop semantics.

### 4.2. Notes on Numeric Types

`double` addition is not strictly mathematically associative in machine arithmetic:

~~~text
(1e16 + (-1e16)) + 1.0 = 1.0
1e16 + ((-1e16) + 1.0) = 0.0   (possible due to rounding)
~~~

Hence floating-point aggregations can differ by a few bits depending on evaluation order, batching, or execution structure. For money, do not use `double` arbitrarily; consider smallest-unit integers or `BigDecimal` with explicit precision rules.

Even `Math.addExact` on integers can throw if a partial sum overflows. With non-negative durations, partial sums cannot exceed the final sum; if a problem permits large offsetting negative values, analyze numeric ranges and overflow policies carefully.

## 5. Two Common `reduce` Variants in Java Streams

### 5.1. `reduce` with Identity

~~~java
long sum = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .reduce(0L, Math::addExact);

long completed = events.stream()
        .filter(e -> e.outcome() == Outcome.COMPLETED)
        .count();
~~~

On an empty stream, `reduce(0L, ...)` returns `0L`. This makes sense when the sum of an empty set is defined as 0.

### 5.2. `reduce` Without Identity

Finding the maximum from an arbitrary list may have no natural starting element, especially when a lower bound is unknown:

~~~java
import java.util.OptionalLong;

OptionalLong maximum = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .max();

maximum.ifPresent(System.out::println);
~~~

Java also provides `stream.reduce(BinaryOperator<T>)`, returning `Optional<T>`:

~~~java
import java.util.Optional;

Optional<LearningEvent> longest = events.stream()
        .reduce((a, b) ->
                a.secondsSpent() >= b.secondsSpent() ? a : b
        );
~~~

When there are no elements, the result is `Optional.empty()`, avoiding dummy sentinel values. For two events with equal duration, the comparison above favors the first argument; if stability independent of batch splitting is needed, add an explicit tie-breaker such as comparing a unique ID.

**Do not reuse streams:** once a Java `Stream` executes a terminal operation like `reduce` or `collect`, it cannot be reused. If multiple calculations are needed, create a new stream from the collection or compute them together in a suitable collector.

## 6. Fold: Combining with an Explicit Traversal Direction

In functional languages, *fold* is the general concept for accumulation:

- **`foldLeft`:** combines from left to right, passing the accumulator as the first argument.
- **`foldRight`:** combines from right to left, passing the accumulator as the second argument.
- The accumulator can have a **different type than the elements**: producing strings, maps, summary records, or trees from a list of numbers.

Java `Stream` does not directly provide `foldLeft`/`foldRight` methods with the same contract as many functional libraries. A clear sequential implementation can be defined on `List`:

~~~java
import java.util.List;
import java.util.function.BiFunction;

static <T, R> R foldLeft(
        List<T> values, R initial,
        BiFunction<R, T, R> combine
) {
    R result = initial;
    for (T value : values) {
        result = combine.apply(result, value);
    }
    return result;
}

static <T, R> R foldRight(
        List<T> values, R initial,
        BiFunction<T, R, R> combine
) {
    R result = initial;
    for (int i = values.size() - 1; i >= 0; i--) {
        result = combine.apply(values.get(i), result);
    }
    return result;
}
~~~

These methods are presented as `static` methods inside a Java class. Example:

~~~java
var numbers = List.of(1, 2);

int left = foldLeft(
        numbers, 10, (acc, number) -> acc - number
);
int right = foldRight(
        numbers, 10, (number, acc) -> number - acc
);

System.out.println(left);  // (10 - 1) - 2 = 7
System.out.println(right); // 1 - (2 - 10) = 9
~~~

The results differ because subtraction is not associative. This is **expected** when designing a fold with a fixed traversal direction.

### 6.1. `fold` and `reduce` Are Not Completely Interchangeable

`reduce` can be seen as a family of accumulation operations, whereas `foldLeft`/`foldRight` specify element-feeding order explicitly. In Java Streams, `reduce` requires an accumulator matching the reduction contract, especially when run in parallel. A sequential fold can run a non-associative rule and produce a new result type, provided a fixed traversal order is acceptable.

Example building a summary record containing element count and total characters from `List<String>`:

~~~java
record TextStats(int count, int characters) {}

TextStats stats = foldLeft(
        List.of("Java", "DOP", "data"),
        new TextStats(0, 0),
        (acc, text) -> new TextStats(
                Math.addExact(acc.count(), 1),
                Math.addExact(acc.characters(), text.length())
        )
);

System.out.println(stats); // TextStats[count=3, characters=11]
~~~

This is a pure transformation; each step constructs a new `TextStats`. It is easy to test, though it can allocate many intermediate records on very large datasets. The next section uses a collector to accumulate inside a local mutable container and construct the immutable result once.

## 7. Collectors (`Collector`): Accumulating Diverse Result Types

In Java Streams, **`collect`** is typically appropriate when the result is a collection, a grouped map, or a multi-field statistical structure.

Compared to `reduce`, a collector describes a lifecycle consisting of:

| Component | Meaning | Example |
| --- | --- | --- |
| `supplier` | Creates a fresh empty accumulator for the pass | `HashMap::new` |
| `accumulator` | Incorporates one element into the accumulator | Incrementing a counter in a map |
| `combiner` | Merges two independently populated accumulators | Summing counts from two maps |
| `finisher` | Converts the accumulator to the public result | Building a record, wrapping in an unmodifiable copy |
| `characteristics` | Additional metadata about collector behavior | `UNORDERED`, `CONCURRENT`, `IDENTITY_FINISH` when actually true |

Most applications should start with built-in collectors, as they express intent clearly.

### 7.1. Counting by Course with `groupingBy` and `counting`

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> eventCountByCourse = events.stream()
        .collect(Collectors.groupingBy(
                LearningEvent::courseId,
                Collectors.counting()
        ));
~~~

`groupingBy` uses `courseId` as the key, and `counting` counts elements in each group. There is no need to manually create a shared mutable `Map` outside the stream.

### 7.2. Total Time by Course

~~~java
Map<String, Long> secondsByCourse = events.stream()
        .collect(Collectors.groupingBy(
                LearningEvent::courseId,
                Collectors.summingLong(LearningEvent::secondsSpent)
        ));
~~~

`summingLong` is convenient for standard reports, but `long` addition can wrap around on overflow. If an **overflow-detection** policy is needed, write a custom collector using `Math.addExact` or a larger numeric type. A readable library helper does not choose business correctness policies on your behalf.

### 7.3. Collecting Filtered Results into a List

~~~java
import java.util.List;

List<String> completedLearnerIds = events.stream()
        .filter(e -> e.outcome() == Outcome.COMPLETED)
        .map(LearningEvent::learnerId)
        .toList(); // Java 16+: unmodifiable list via API.
~~~

`Stream.toList()` since Java 16 produces an unmodifiable list. If `null` elements must be forbidden, `Collectors.toUnmodifiableList()` checks for them during collection. In either case, if elements themselves are mutable objects, those elements can still be mutated.

**Choosing a collector by desired output:**

- A single number: `sum`, `count`, `reduce`.
- An optional single value: `max`, `min`, `reduce(BinaryOperator)`.
- A set: `toSet`, `toUnmodifiableSet`.
- A map by key: `toMap`; specify duplicate-key handling.
- Multiple groups: `groupingBy` with a downstream collector.
- A multi-metric summary record: a custom `Collector` when built-in collectors become awkward.

## 8. Writing a Custom Collector to Build a Statistical Snapshot

Suppose each course needs two metrics: total study seconds and count of completed sessions. Running `groupingBy` twice would scan the data twice. We can gather both in **one local accumulator per group**.

The following example is a **standalone Java 17 program**, savable as `CourseReportDemo.java`:

~~~java
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class CourseReportDemo {
    private CourseReportDemo() {}

    enum Outcome { STARTED, COMPLETED }

    record LearningEvent(
            String learnerId,
            String courseId,
            long secondsSpent,
            Outcome outcome
    ) {
        LearningEvent {
            learnerId = Objects.requireNonNull(
                    learnerId, "learnerId"
            ).strip();
            courseId = Objects.requireNonNull(
                    courseId, "courseId"
            ).strip();
            Objects.requireNonNull(outcome, "outcome");

            if (learnerId.isEmpty() || courseId.isEmpty()
                    || secondsSpent < 0) {
                throw new IllegalArgumentException(
                        "Invalid learning event"
                );
            }
        }
    }

    record Summary(long totalSeconds, long completedEvents) {}

    // Intermediate state only, never exposed in the public API.
    private static final class SummaryAccumulator {
        long seconds;
        long completed;

        void add(LearningEvent event) {
            seconds = Math.addExact(
                    seconds, event.secondsSpent()
            );
            if (event.outcome() == Outcome.COMPLETED) {
                completed = Math.addExact(completed, 1L);
            }
        }

        SummaryAccumulator merge(SummaryAccumulator other) {
            seconds = Math.addExact(seconds, other.seconds);
            completed = Math.addExact(completed, other.completed);
            return this;
        }

        Summary finish() {
            return new Summary(seconds, completed);
        }
    }

    private static Collector<
            LearningEvent, SummaryAccumulator, Summary
    > summaryCollector() {
        return Collector.of(
                SummaryAccumulator::new,
                SummaryAccumulator::add,
                SummaryAccumulator::merge,
                SummaryAccumulator::finish
        );
    }

    public static Map<String, Summary> report(
            List<LearningEvent> events
    ) {
        Objects.requireNonNull(events, "events");

        Map<String, Summary> result = events.stream()
                .collect(Collectors.groupingBy(
                        LearningEvent::courseId,
                        TreeMap::new,
                        summaryCollector()
                ));

        // Copy so the public API result cannot be mutated.
        return Collections.unmodifiableMap(
                new TreeMap<>(result)
        );
    }

    public static void main(String[] args) {
        var events = List.of(
                new LearningEvent(
                        "U01", "JAVA", 60, Outcome.STARTED
                ),
                new LearningEvent(
                        "U02", "JAVA", 90, Outcome.COMPLETED
                ),
                new LearningEvent(
                        "U03", "SQL", 120, Outcome.COMPLETED
                ),
                new LearningEvent(
                        "U01", "JAVA", 30, Outcome.COMPLETED
                )
        );

        System.out.println(report(events));
        // {JAVA=Summary[totalSeconds=180, completedEvents=2],
        //  SQL=Summary[totalSeconds=120, completedEvents=1]}
    }
}
~~~

**Key observations:**

1. `LearningEvent` is contracted data with stable components.
2. `SummaryAccumulator` is **internal temporary state** used solely for computation. Never return this class to callers.
3. `supplier` creates a fresh accumulator; `add` absorbs an event; `merge` combines two accumulators; `finish` produces a `Summary` record.
4. With `groupingBy`, the downstream collector runs independently per `courseId` group.
5. `TreeMap` places keys in natural order for stable report presentation. The resulting map is copied and wrapped with `unmodifiableMap`; `Summary` records contain no mutable components.
6. `Math.addExact` guards against overflow. Given `secondsSpent >= 0` and non-negative event counts, splitting batches cannot create a partial sum larger than the final sum as long as the final sum fits in `long`.

**Core DOP insight:** a system can use mutation **strictly inside the ownership scope of a computation** and then return an immutable value across the API boundary. This eliminates shared mutable state without allocating a new record on every single event.

### 8.1. Why Must `merge` Be Exact?

When running a parallel stream, the library can allocate two independent accumulators:

~~~text
Worker A -> SummaryAccumulator(seconds=150, completed=1)
Worker B -> SummaryAccumulator(seconds=150, completed=2)

merge(A, B) -> SummaryAccumulator(seconds=300, completed=3)
finish()    -> Summary(totalSeconds=300, completedEvents=3)
~~~

`merge` must combine **every field** properly; forgetting to merge `completed` causes missing counts in reports. The combiner must also be consistent across arbitrary batch splits. With non-negative integer counts, addition preserves the contract.

Declare `CONCURRENT` only when the accumulator genuinely supports multiple threads updating **the exact same container** safely and correctly. In the collector above, `SummaryAccumulator` is not thread-safe; it omits `CONCURRENT`, so the stream framework manages accumulating into separate containers and merging them properly.

## 9. Important Trap: Do Not Use `reduce` to Mutate a Mutable Container

A common bug is using three-argument `reduce` to append elements into a collection passed as the identity:

~~~java
// WRONG example: do not use in applications.
var wrong = events.parallelStream().reduce(
        new java.util.ArrayList<String>(),
        (list, event) -> {
            list.add(event.courseId()); // Mutates the accumulator itself.
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
~~~

**Why is this wrong?** `reduce(identity, accumulator, combiner)` is designed for reductions obeying identity, associativity, and accumulator-combiner compatibility, without side effects on the source or uncontrolled shared state. Mutating and returning the same `identity` list violates parallel execution assumptions; multiple workers can share that mutable reference, leading to corrupted results or exceptions.

The right way is **`collect`**, because a collector allocates separate containers via `supplier` and merges them properly:

~~~java
var ids = events.parallelStream()
        .map(LearningEvent::courseId)
        .collect(java.util.stream.Collectors.toList());
~~~

Or if an unmodifiable list preserving encounter order is desired:

~~~java
var ids = events.stream()
        .map(LearningEvent::courseId)
        .toList();
~~~

If you want a transformation returning **a new record at every step** and allocation cost is negligible, an immutable accumulator works; when the result is a large collection, `collect` matches the problem much better.

### 9.1. Distinguish Three-Argument `reduce` from Three-Argument `collect`

Java has two easily confused three-argument signatures:

~~~text
reduce(identity, accumulator, combiner)
collect(supplier, accumulator, combiner)
~~~

In `reduce`, `identity` is **a value**, and the accumulator combines values to return **a new value**. In `collect`, `supplier` is a **factory creating a fresh container**, the accumulator can mutate its private container, and the combiner merges temporary containers.

Do not mechanically copy a mutating accumulator from `collect` into `reduce`. What matters is the API contract, not a similar argument count.

## 10. Combining Order-Sensitive Computations with Batchable Ones

Not every aggregation can ignore ordering.

**Batchable and mergeable when rules hold:** counting elements, summing compatible values, taking set unions of IDs, or merging statistics with a valid `merge` function.

**Order-sensitive:** building a chronological log, finding the "last" record, computing a balance across stateful transactions, or evaluating a non-associative expression.

For example, "the last learning event" must specify:

- "Last" by `completedAt` timestamp or by arrival order?
- If two events share a timestamp, which ID/sequence number breaks ties?
- If the source stream is unordered, what order is guaranteed?

A "latest" rule with a well-defined total-order comparison key can use `max`; logic depending on "state after every step" may need a sequential fold or ordered per-key processing.

**When using `parallelStream`**, Java may split data and merge intermediate results arbitrarily. Favor associative, side-effect-free accumulations; never rely on lambda execution order or behavior that happens to work on a tiny sample.

## 11. State in DOP: Local While Computing, Stable When Published

A typical pipeline looks like:

~~~mermaid
flowchart TD
    A["Events from API / file / message"] --> B["Validate and normalize"]
    B --> C["List or stream of LearningEvent"]
    C --> D["map / filter / partition"]
    D --> E["reduce / fold / collect"]
    E --> F["Summary record and result snapshot"]
    F --> G["Report / API / controlled cache"]
~~~

At every boundary, answer:

1. **Is the input valid?** Types/records do not automatically check cross-record constraints such as duplicate events or missing reference keys.
2. **What is the accumulation?** A scalar number, multi-field counter, grouped map, or list?
3. **Must order be preserved?** Picking "last" differs from counting.
4. **Is mutable state shared?** Do not update a shared map across multiple stream branches without proper synchronization design.
5. **What does the caller receive?** Records or collections with explicit contracts; never expose a mutable accumulator still used for ongoing computation.
6. **Must results be reused across batches?** Define merge functions and versions to combine or update reports safely.

A pure reduction over inputs is easy to test:

~~~text
aggregate(events) -> summary
aggregate(events) -> same summary (if input and rules are unchanged)
~~~

If instead accumulation mutates a global variable, results depend on prior calls and interleaved threads, making behavior hard to reproduce—especially during testing and data replay.

## 12. How Reduce/Fold/Collector Relate to Batching, Memory, and SIMD

In DOP, **data representation** and **access patterns** heavily influence cost. The same summation can run over objects, primitive arrays, or columnar data.

### 12.1. Reducing Overhead with Primitive Streams and Loops

For one million Java events, the following still accesses each object:

~~~java
long total = events.stream()
        .mapToLong(LearningEvent::secondsSpent)
        .sum();
~~~

`mapToLong` creates a primitive stream stage, avoiding intermediate `Long` boxing typical of `map(LearningEvent::secondsSpent)` followed by boxed summation. Yet the list of records **still consists of heap objects**; Java records do not automatically lay out fields contiguously like a struct array.

If the input is already `long[] durations`, a primitive loop is both clear and low-overhead:

~~~java
static long checkedTotal(long[] durations) {
    long result = 0L;
    for (long duration : durations) {
        if (duration < 0) {
            throw new IllegalArgumentException("Negative duration");
        }
        result = Math.addExact(result, duration);
    }
    return result;
}
~~~

This is still **semantically a `reduce`**, even without calling `.reduce()`. Never force every algorithm into a Stream chain if a loop expresses the contract better.

### 12.2. Array of Structures (AoS) vs. Structure of Arrays (SoA)

Suppose a report only needs `secondsSpent`:

~~~text
Logical AoS:
  Event(U01, JAVA, 60, STARTED)
  Event(U02, JAVA, 90, COMPLETED)
  Event(U03, SQL, 120, COMPLETED)

SoA:
  learnerIds: [U01, U02, U03]
  courseIds:  [JAVA, JAVA, SQL]
  durations:  [ 60,   90, 120]
  outcomes:   [ S,    C,   C  ]
~~~

SoA allows contiguous scanning of numeric columns without reading unrelated fields. However, it requires aligned column indices, incurs conversion cost from records, and complicates whole-record access. For small datasets or reports reading many fields, AoS can be preferable.

Grouped accumulation still needs key representation: `Map<courseId, SummaryAccumulator>`, key sorting, or indexing depending on volume. **Optimal memory layout never replaces a correct combination rule.**

### 12.3. Batching and SIMD

**Batch processing** splits data into chunks, reduces each chunk, and merges results. For correctness, `merge` must satisfy the corresponding identity and associativity contracts. Counting and summing are common fits.

**SIMD** (Single Instruction, Multiple Data) processes multiple numbers with hardware vector instructions. Homogeneous primitive arrays and linear math favor vectorization, though Java/JVM does not guarantee vectorization merely because you call `reduce` or `sum`. Range checks, irregular map lookups, overflow checks, and conditional branches all influence optimization strategies.

With **ECS** (Entity–Component–System), a system can reduce a component attribute across many entities; columnar component storage can accelerate scans. Nevertheless, ECS and SIMD are architectural/performance choices, not prerequisites for understanding or using `reduce`.

### 12.4. Measure What Truly Needs Optimization

When benchmarking alternatives, evaluate:

- Record count, group key count, and distribution of records per key.
- Filter selectivity, fields read, numeric types, and overflow policies.
- Boxing, allocation, GC overhead, and intermediate containers.
- Memory access patterns, locality, and index-building or AoS/SoA conversion costs.
- End-to-end pipeline latency, not just one isolated summation loop.
- Thread count, batch size, split/merge overhead, contention, and ordering changes.
- Correctness: both strategies must match the contract, including empty inputs and conflicts.

A `parallelStream` can be slower than a sequential stream when datasets are small, per-element work is light, or split/merge overhead dominates. Enable parallelism only after verifying correctness and measuring on the target system.

## 13. Common Mistakes

**Mistake 1 — Treating `reduce` as an arbitrary loop.** Java Streams require appropriate associativity; subtraction or order-dependent logic should not be shoved into a parallel reducer.

**Mistake 2 — Wrong identity.** Initializing a sum with `1` instead of `0` skews the result. When the identity is applied across multiple parallel splits, the error grows with split count.

**Mistake 3 — Using `reduce` to mutate a list/map.** Shared mutable identities and side-effecting accumulators break the reduction contract. Use `collect` with a dedicated supplier, accumulator, and combiner.

**Mistake 4 — Combiner omits a field.** Merging `seconds` while forgetting `completed` looks fine sequentially but produces wrong reports when split across batches.

**Mistake 5 — Relying on `HashMap` iteration order.** Hash maps do not guarantee key order; sort or use `TreeMap` with an explicit comparator when stable report ordering is needed.

**Mistake 6 — Treating `double` addition as strictly associative.** Rounding errors can alter outputs across batch splits. Define precision requirements and pick appropriate numeric types.

**Mistake 7 — Ignoring empty streams.** `reduce(identity, op)` returns the identity, whereas `reduce(op)` returns `Optional.empty()`; callers must understand empty-set semantics.

**Mistake 8 — Assuming collectors always return immutable collections.** `Collectors.toList()` guarantees neither a specific type nor immutability. If the API promises a snapshot, finish with an unmodifiable collection or defensive copy.

**Mistake 9 — Parallelizing before validating data.** Duplicates, broken references, or contract-violating reducers remain bugs no matter how fast SIMD or threads run.

**Mistake 10 — Writing overly long, hard-to-verify pipelines.** A clearly named loop is sometimes easier to understand than deeply nested `map`/`flatMap`/`collect` stages. DOP emphasizes data contracts and flow, not a mandatory syntactic style.

## 14. Practice Exercise

**Context:** an analytics service has one million `LearningEvent` records and needs a report by `courseId`:

- `totalSeconds`: total study seconds, requiring overflow detection.
- `completedCount`: number of events with `outcome == COMPLETED`.
- `distinctLearners`: number of distinct learners per course.
- `latestEvent`: the most recent event if an `occurredAt` field is present.

### Requirements

1. For each metric, decide whether `reduce`, `fold`, or `Collector` is clearer, and explain why.
2. Write a `Collector` accumulating `totalSeconds` and `completedCount` in one pass, using a local accumulator and a finisher returning an immutable record.
3. Add a `Set<String>` to count distinct learners. How must `merge` combine the sets under parallel execution?
4. Define ordering for `latestEvent`. If `occurredAt` ties, propose a tie-breaker key for a deterministic comparison rule.
5. Test empty input, single event, duplicate learners, two distinct courses, very large totals, and `null` inputs. State which inputs are contract-valid and how errors are reported.
6. Compare sequential execution, parallel streams, and database batch aggregation. Explain how to verify that two approaches produce equivalent results per numeric policy.

### Solution Hints

- `totalSeconds` and `completedCount` can be accumulated via associative addition with proper identities; combine both in a single `Collector` when reporting on the same group.
- `distinctLearners` requires accumulating a set of keys; use a separate `Set` per accumulator and `addAll` inside `merge` on a locally owned set. When publishing, return only the count or an immutable copy, never exposing a mutable set.
- `latestEvent` needs a timestamp field and a tie-breaker comparison key; relying purely on message arrival order without guaranteed source ordering yields unstable results.
- To prevent batch-split discrepancies, compare reports across different partitionings and verify combiners/identities. If overflow is disallowed, use `Math.addExact` or wider numeric types as needed.
- If a group has an extremely large number of distinct learners, `Set` memory scales with distinct keys; consider approximate cardinality algorithms **only when** the contract permits approximate results with published error bounds.

### Extension Challenge: Implementing Fold Yourself

Use `foldLeft` from section 6 to accumulate `TextStats` and compare against a collector using a mutable accumulator. Measure temporary record allocations, GC cost, and runtime for lists of `1,000`, `100,000`, and `1,000,000` elements. Explain why a higher-allocation version can still be easy to test and fast enough for small datasets.

## 15. Self-Check Questions

1. What are identity and associativity for a reducer? Give one valid and one invalid example.
2. Why do `reduce(0L, Math::addExact)` and `max()` differ on an empty stream?
3. How does `foldLeft` differ from `foldRight` when the operator is subtraction?
4. Why is Java `Stream.reduce` unsafe for a mutable accumulator like `ArrayList`?
5. What roles do supplier, accumulator, combiner, and finisher play in a `Collector`?
6. Why must a non-thread-safe accumulator never be marked `CONCURRENT`?
7. How can `groupingBy` be combined with `counting` or `summingLong`?
8. Why can summing `double` values in parallel differ from sequential summation?
9. When must encounter order be preserved, and when can order be ignored?
10. Why might batch collection use contiguous/SoA memory internally while the public API still returns immutable records?

## 16. Summary

**Reduce** combines elements according to an explicit associative rule and identity. **Fold** emphasizes traversal direction and allows accumulating into a different result type. **Collector** describes creating, updating, merging, and finishing a result structure—especially useful when grouping data or computing multiple metrics at once.

In Data Oriented Programming, pick tools that accurately reflect your **data contracts** and **processing patterns**. Accumulation can use local mutable state to avoid extra allocations, then publish clear values across the API boundary. For safe parallelism or batching, ensure valid merge rules, controlled side effects, and well-defined ordering. Evaluate the performance of `reduce`, `fold`, collectors, SoA, or SIMD by starting with **correctness first, then measuring on real workloads**.

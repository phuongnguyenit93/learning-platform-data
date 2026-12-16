# Lazy Evaluation Causing Reference Retention and Repeated Computation

**Lazy evaluation** means **not performing a computation until the result is actually needed**. This mindset avoids unnecessary work, supports large data sources, and creates composable pipelines. However, laziness **does not mean always faster or using less memory**.

Two costs are frequently overlooked:

1. **Longer reference retention:** a deferred computation still needs its data to run later. A `Supplier`, lambda, Stream, iterator, or queued task may still hold references to a large source, preventing the garbage collector (GC) from reclaiming it.
2. **Repeated computation:** a lazy computation **without caching** can re-run every time it is requested. For instance, calling `supplier.get()` twice normally runs twice, rather than computing once and reusing.

This lesson belongs to the **Performance and Resources** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects **pure functions, immutable data, higher-order functions, composition, and lazy evaluation** with practical Java decisions: object lifetimes, GC reachability, Stream pipelines, `Supplier`, memoization, buffers, and I/O resources. We will also distinguish **deferring work** from **memoizing results**, **live references** from **memory leaks**, and **single-call cost** from **whole-lifecycle system cost**.

**Scope:** foundational examples use Java 8+. Newer APIs note their versions: `Stream.takeWhile`/`dropWhile` and `Optional.or` from Java 9; `Stream.toList()` from Java 16. Standalone snippets may keep imports near the code; "complete program" examples provide all required imports.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **eager evaluation**, **lazy evaluation**, **memoization**, and **policy-driven caching**.
2. Explain why a live closure or Stream can keep source data **reachable**, extending memory lifetimes.
3. Draw the reference graph between a long-lived object, a `Supplier`, and a large dataset.
4. Show when a `Stream` actually executes intermediate operations and why side effects in `map`/`peek` should not be used as mandatory gauges.
5. Explain why calling `Supplier.get()` twice can compute twice, and why a **consumed Stream** cannot be reused.
6. Separate **CPU cost, invocation count, allocation volume, retained memory, and peak heap**.
7. Choose **eager snapshots**, **lazy suppliers**, **memoized suppliers**, or **bounded caches** appropriately.
8. Write a simple `MemoizedSupplier<T>` with concurrency control, understanding `null` and exception policies.
9. Recognize resource-retention risks when using `Files.lines`, `Stream`, and iterators over lifecycle-bound sources.
10. Analyze buffering costs of `sorted`, `distinct`, `limit`, and infinite sources, avoiding the assumption that every lazy pipeline streams in constant memory.
11. Select benchmark/profiler techniques to distinguish **repeated computation** from **reference retention**.
12. Design APIs expressing computation timing, ownership, and resource lifecycles clearly.

## 1. Four Concepts That Look Similar Yet Differ

| Mechanism | When Does It Run? | Does It Remember Results? | Typical Risks |
| --- | --- | --- | --- |
| Eager | When creating/evaluating expression | Result created immediately; retention depends on caller | Computing unused values, premature allocation |
| Uncached lazy | When requested | **Not by default** | Recomputing many times; retaining inputs until execution |
| Memoization | First time requested; subsequent calls reuse result | **Yes**, by scope and key | Retaining results, stale when data changes |
| Bounded cache | On demand, with hits/misses/eviction | Yes, bounded/refreshed by policy | Staleness, memory, synchronization, key explosion |

An eager example:

```java
long total = expensiveCalculation(); // Runs immediately.
```

A lazy example:

```java
Supplier<Long> deferred =
    () -> expensiveCalculation();    // Has not run yet.

long first = deferred.get();          // Runs.
long second = deferred.get();         // Typically runs again.
```

`expensiveCalculation()` is an assumed function returning `long`. Laziness here simply **wraps an action in a zero-argument function**. Creating a `Supplier` **does not automatically make it memoized**.

Conversely:

```java
long result = expensiveCalculation();

Supplier<Long> alreadyComputed = () -> result;
```

This is not lazy computation of `expensiveCalculation` itself: the calculation already ran **before** the `Supplier` was created; the supplier merely returns an existing value.

**Key point:** ask two questions separately: *when does it execute?* and *when/how long is the result kept?*

## 2. Distinguish Allocated Memory from Retained Memory

When saying "lazy wastes memory", distinguish:

- **Allocation:** how many objects/bytes are created during an execution window.
- **Live/reachable objects:** objects still having strong reference paths from GC roots per runtime model.
- **Retained size:** memory that would be freed if an object or reference group were freed, per tool retention-graph analysis.
- **Peak heap:** highest memory usage while the pipeline runs.
- **GC pressure:** impact on allocation/collection, pauses, and throughput.

A lazy pipeline can **reduce allocation** if a branch is never used, yet **extend source lifetime** if held inside a long-lived object. A cache can cut CPU executions yet **increase retained heap** by holding results.

Not every live reference is a memory leak. A **leak** typically refers to memory no longer needed for program goals remaining reachable due to faulty retention policies. Some live references are completely legitimate because lazy results **will be used later**.

## 3. Why Must an Unexecuted Computation Retain Data?

Suppose we generate a report based on many records:

```java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collectors;

final class ReportRequest {
    private final Supplier<List<String>> deferredLines;

    ReportRequest(List<Invoice> invoices) {
        this.deferredLines = () -> invoices.stream()
            .map(Invoice::summary)
            .collect(Collectors.toList());
    }

    List<String> lines() {
        return deferredLines.get();
    }
}
```

`Invoice` is an assumed business type with `summary()` returning `String`.

If `ReportRequest` is placed in a long-lived queue or cache, its supplier can **capture the reference to `invoices`**. Although `lines()` has not been called, the system still needs source data so it can run later.

Typical reference graph:

```mermaid
flowchart LR
    A["Long-lived queue / registry"] --> B["ReportRequest"]
    B --> C["Supplier lambda"]
    C --> D["List<Invoice>"]
    D --> E["Invoice and related data"]
```

If there is a strong reference path from a GC root to `ReportRequest`, then to `Supplier`, then to `invoices`, the corresponding objects **may not be collected yet**. Exactly where and how long they stay alive depends on **implementation, liveness, and JVM optimizations**, yet the design principle stands: **deferred actions must retain enough inputs to execute when demanded**.

### Do Not Confuse Retaining a *List* with Copying Data

The lambda above does not automatically copy `invoices`. It may hold **the same reference** to the list passed by the caller.

If the caller modifies the list before `lines()` runs, report content can reflect data **at call time**, not **at request creation time**. That is both a memory issue and a **snapshot/determinism semantics** issue.

**Lesson:** when creating lazy work, state clearly whether inputs are **snapshots** or **references to live state**.

## 4. Capturing Can Retain the Whole `this` Object

A lambda invoking an instance method can capture `this`:

```java
final class ReportService {
    private final LargeCatalog catalog;

    ReportService(LargeCatalog catalog) {
        this.catalog = catalog;
    }

    Supplier<String> deferredName(String sku) {
        return () -> lookupName(sku);
    }

    private String lookupName(String sku) {
        return catalog.nameOf(sku);
    }
}
```

`LargeCatalog` is an assumed type holding large data.

Here the lambda calls `lookupName` on the current instance, thus retaining a reference to the `ReportService` object; through the `catalog` field, a large amount of data can remain reachable.

A variant when logic needs only a small value:

```java
String resolvedName = catalog.nameOf(sku);

Supplier<String> answer =
    () -> resolvedName;
```

This variant **pre-computes the name**; the supplier retains only the name string, usually far smaller, at the trade-off of **no longer deferring the catalog lookup**.

If true deferral is desired, decide what must be kept for the future: **the whole catalog, a key to query again later, or a small prepared snapshot**. No lambda syntax tweak erases the need to retain data that future computation genuinely needs.

### Do Not Think Every Closure Retains Every Local Variable

Java lambdas capture **the values actually used**, not the entire enclosing stack frame by default. Example:

```java
int smallNumber = 7;
Supplier<Integer> s = () -> smallNumber * 2;
```

There is no reason to expect an unrelated large list in the same method to be captured merely for being in scope. Conversely, **capturing `this` or a large object** can pull along the entire object graph it references.

## 5. Reachability: GC Does Not Know "I No Longer Want This Data"

GC reclaims objects based on **reachability through references**, not whether the programmer feels data is "no longer needed" logically.

Example:

```java
final class PendingJob {
    final Supplier<Integer> calculation;

    PendingJob(List<byte[]> chunks) {
        calculation = () -> chunks.size();
    }
}
```

If `PendingJob` stays in a long-lived queue, the `chunks` list and its inner byte arrays can stay reachable even though the calculation **only needs the size**.

An alternative design:

```java
final class PendingJob {
    final Supplier<Integer> calculation;

    PendingJob(List<byte[]> chunks) {
        int count = chunks.size();
        calculation = () -> count;
    }
}
```

Now the closure needs only an `int`. After the constructor finishes, **assuming no other references** to the list exist, GC can reclaim the source without keeping it for the job.

This illustrates **narrowing capture scope**: extracting the exact small, immutable value needed.

### Why Is "Setting Local Variable = null" Not a Universal Fix?

If a closure or object still holds a reference to the source, clearing a different local variable **does not sever that reference path**. Moreover, the JVM/JIT can optimize liveness and collection independently of lexical variable scope. Better design limits **object ownership and lifecycles** rather than scattering `someVariable = null` without clear reason.

## 6. Java Streams Are Lazy, Yet Single-Use

A Stream pipeline typically **does not run intermediate operations** when first constructed:

```java
import java.util.List;
import java.util.stream.Stream;

Stream<String> pipeline = names.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty());
```

`names` is an ordered `List<String>`.

When calling a terminal operation:

```java
long count = pipeline.count();
```

the Stream is consumed. You must not call another terminal operation on `pipeline` itself:

```java
// Invalid after pipeline has been consumed:
// pipeline.findFirst();
```

By the Stream contract, a Stream **may be operated on only once**; reusing it throws `IllegalStateException`. Do not store a Stream object expecting to re-run it like a collection.

### One Source, Multiple Evaluations

To run a pipeline multiple times, **create a fresh Stream** from the source (if the source remains valid):

```java
Supplier<Stream<String>> streamFactory =
    () -> names.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty());

long count = streamFactory.get().count();

List<String> result = streamFactory.get()
    .collect(Collectors.toList());
```

**Two `get()` calls create two different Streams.** Pipeline steps can be traversed/computed **again**. The Supplier does not cache results from the prior terminal run.

**Note:** when using a *stream factory*, the caller is responsible for **closing the Stream** if the source holds closeable resources, and not using the factory after the source lifecycle ends.

## 7. `Supplier<T>` Is a Recipe, Not a Cache

An easily observed example:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger calls = new AtomicInteger();

Supplier<Integer> compute = () -> {
    calls.incrementAndGet();
    return 40 + 2;
};

int first = compute.get();
int second = compute.get();

System.out.println(first);       // 42
System.out.println(second);      // 42
System.out.println(calls.get()); // 2
```

This example intentionally uses a counter to **observe execution counts**, not to encourage putting shared mutable state into pure business functions.

Identical outputs **do not prove single execution**. If the computation takes 200 ms or allocates large arrays, calling it repeatedly incurs real cost.

### Invoking Lazily in Multiple Places

```java
Supplier<Summary> summary =
    () -> summarize(source);

reportA(summary.get());
reportB(summary.get());
```

`Summary`, `summarize`, `reportA`, `reportB`, and `source` are assumed components. Since two places call `.get()`, `summarize(source)` may run **twice**.

Three deliberate options:

1. **Compute once and pass the value** if both places definitely need the result.
2. **Memoize** if it might go unused and you want at most one computation.
3. **Keep uncached lazy** if each call **needs fresh data** or the computation is cheap.

Neither "lazy is always good" nor "caching is always good" should be the default.

## 8. `orElseGet` Defers Fallback, Yet Every Call Is a Fresh Decision

Java 8 example:

```java
Optional<String> username = Optional.empty();

Supplier<String> fallback =
    () -> expensiveLookup();

String first = username.orElseGet(fallback);
String second = username.orElseGet(fallback);
```

`expensiveLookup()` is an assumed potentially costly function. Since the Optional is empty both times, `fallback` may be called **twice**. `orElseGet` does not cache results across calls.

Compare with:

```java
String first = username.orElse(expensiveLookup());
```

`orElse` evaluates its argument **eagerly before the call**, even when the Optional **is present**. Thus using `orElseGet` to defer fallback evaluation is right, yet **lazy** and **memoized** remain distinct contracts.

If the fallback performs I/O, both `orElse` and `orElseGet` **can produce side effects**. Deferral does not turn I/O into a pure function.

## 9. Lazy Evaluation and Short-Circuiting: Saving Work When the Rest Is Unneeded

A real advantage of laziness is stopping early:

```java
int firstEvenSquare = IntStream.rangeClosed(1, 1000)
    .map(n -> n * n)
    .filter(n -> n % 2 == 0)
    .findFirst()
    .orElse(-1);
```

With a sequential pipeline having encounter order, finding the first match does not need to materialize all results. The first qualifying value is `4`.

Another example:

```java
List<Integer> firstTen = IntStream.iterate(0, n -> n + 1)
    .limit(10)
    .boxed()
    .collect(Collectors.toList());
```

The `iterate` source can generate infinitely, yet `limit(10)` makes the pipeline finite at the first ten elements.

**Limitations:**

- Stateful operations such as `sorted` may need to buffer many elements before producing the first output.
- `distinct` must track seen elements, depending on Stream type and ordering requirements.
- `filter` must scan until enough elements pass; if none do, an infinite source **may never terminate**.
- `findFirst` on parallel ordered pipelines can incur coordination overhead to preserve encounter order.
- Some terminal operations can exploit known source size and skip unnecessary stages to compute results; **side effects in `map`/`peek` are not guaranteed to execute as a counter**.

**Conclusion:** laziness helps **skip unneeded work**, but does not guarantee **the work that does run is cheap**.

## 10. Why Not Use `peek` to "Measure Guaranteed Map Executions"?

An experiment:

```java
List<Integer> values = Arrays.asList(1, 2, 3, 4);

long count = values.stream()
    .map(n -> {
        System.out.println("map " + n);
        return n * 2;
    })
    .count();
```

Depending on JDK version/source properties, `count()` can determine count from a `SIZED` source **without running the mapper**, since `map` does not change element count. Thus **log lines must not be treated as a guaranteed semantic measurement of evaluation**.

Good practices:

- Use **benchmarks/profilers** to measure CPU, allocation, and timing.
- Keep callbacks in `map`/`filter` **stateless and non-interfering**.
- If illustrating execution counts in an educational snippet, use a terminal operation that genuinely consumes transformed data and note it is **only an example observation**, not a callback invocation contract.
- Never use `peek` for auditing, billing, mutating data, or once-only business logic.

This is a key link between performance and FP: when callbacks are **pure**, the runtime can optimize or alter execution strategies without breaking contractually observable outputs.

## 11. Laziness Does Not Always Retain All Data

Do not turn the warning "lazy retains references" into a claim that **every Stream always retains the whole source**.

Example:

```java
int value = IntStream.range(0, 10_000)
    .filter(n -> n % 7 == 0)
    .findFirst()
    .orElse(-1);
```

The pipeline is **created and consumed in one short expression**, never stored in a long-lived field. Intermediate objects quickly become unreachable once done; the runtime can also optimize them away.

Reference-retention warnings matter most when:

- A `Supplier`/closure holding large data sits in a long-lived queue or field.
- An unconsumed or partially consumed Stream/iterator is kept around.
- An async task waits in a queue with a closure capturing large objects.
- Caches or listener lists hold functions capturing `this`.
- A lazy node retains an earlier branch for potential recomputation.
- An I/O source stays unclosed after use completes.

**Inspect the actual reference graph**, rather than judging solely from the keywords `stream()` or `lazy`.

## 12. Keeping an Unconsumed Stream Can Extend Source Lifetime

Illustrative sketch:

```java
final class DeferredSearch {
    private final Stream<Invoice> pending;

    DeferredSearch(List<Invoice> source) {
        this.pending = source.stream()
            .filter(Invoice::isPaid);
    }

    long count() {
        return pending.count();
    }
}
```

`Invoice` is an assumed type with `isPaid()`.

While `DeferredSearch` stays alive before `count()`, Stream components can retain **the source and traversal state**. If the list is large, keeping the pending pipeline extends related objects' lifetimes.

This design also has a **single-use** flaw: after the first `count()`, subsequent calls cannot reuse `pending`.

A more intentional API:

```java
final class DeferredSearch {
    private final List<Invoice> source;

    DeferredSearch(List<Invoice> source) {
        this.source = source;
    }

    long count() {
        return source.stream()
            .filter(Invoice::isPaid)
            .count();
    }
}
```

This change gives each call a fresh Stream, **yet still holds the source** in a field and can recompute on every call. It does **not** solve reference retention if `DeferredSearch` is long-lived; it only clarifies part of the contract.

If re-querying the source is unnecessary, you can compute a **small snapshot or eager result** and drop the large source reference afterward.

## 13. Small Snapshots to Avoid Capturing Large Object Graphs

Suppose a job only needs total element count or a config key:

```java
List<LargeRecord> hugeSource = loadRecords();
```

`LargeRecord` and `loadRecords` are assumed components.

Avoid:

```java
Supplier<Integer> work = () -> hugeSource.size();
```

if the job is long-lived and the entire dataset is only used for its size.

Replace with:

```java
int sizeAtScheduling = hugeSource.size();
Supplier<Integer> work = () -> sizeAtScheduling;
```

**Explicit trade-off:**

- The first variant reads **size at execution time** and may retain the source.
- The second variant uses **a snapshot at scheduling time** and need not retain the source.
- The two approaches **differ in semantics** if the source changes between those times.

When switching to eager/snapshot, do not look only at "less memory". Confirm with the business **which point-in-time snapshot is required**.

## 14. Lazy Evaluation and Deferred Failures

A deferred computation also defers **exceptions and resource access**:

```java
Supplier<Long> later = () -> {
    return Math.divideExact(100L, 0L);
};
```

*Syntax note:* Java has no `Math.divideExact`. To illustrate division failure, use `/` and catch `ArithmeticException` when the denominator is `0`:

```java
Supplier<Long> later = () -> 100L / 0L;
```

Creating `later` throws no error since the body hasn't run. `later.get()` throws `ArithmeticException`. Still, literal `0L` draws immediate attention in code reviews; real code gets denominators from validated/checked input data.

A more practical example:

```java
Supplier<Long> deferredDivision =
    () -> divide(numerator, denominator);
```

where `divide` is an assumed function checking `denominator != 0`; errors occur **when calling `get`**.

**Design consequences:**

- Stack traces/errors appear at the later usage site, not where the job was created.
- Inputs may have become invalid, security context may have changed, or connections may have closed.
- Multiple `get()` calls may throw the same exception **repeatedly** unless errors are cached.
- Define who catches errors, who retries, and resource lifecycles.

Laziness does not eliminate errors; it **shifts when errors surface**.

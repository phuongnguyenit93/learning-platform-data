# Lazy Execution and Single-Use Stream Rules

In **DATA_PROCESSING**, a data processing pipeline often needs to normalize, filter, transform, group, join, and aggregate. The Java Stream API allows expressing a chain of operations such as `filter`, `map`, and `collect` concisely, but execution outcomes depend on **two foundational rules**: most intermediate operations are **lazily evaluated**, and **each `Stream` object is a single-use (*one-shot*) processing flow**. Beginners often confuse declaring a pipeline with having already processed data, or store a Stream variable and try to reuse it to produce two different reports.

This lesson in the **Java Stream** chapter explains precisely when data is traversed, why many operations do not run immediately, the rules for triggering execution via a *terminal operation*, exceptions when a stream has already been consumed or closed, how to recreate streams safely, and how this relates to Collections, file I/O, testing, batch, and distributed streaming. Examples use **Java 17**, clearly distinguishing the Stream API inside a single JVM from long-running event streaming systems.

**Keep in mind first:** *A Stream is a description of a traversal/computation process rather than a collection holding precomputed results.* Declaring a pipeline is not the same as running it; after running a terminal operation, **never reuse the same Stream object**. To compute another result, create a **new Stream** from a still-valid source or store **materialized results**.

## 1. Distinguishing collections, data sources, and Stream pipelines

Consider a list of records:

~~~java
List<Integer> amounts = List.of(50, 120, 200, 80);
~~~

A collection like `List` stores elements and can usually be traversed multiple times:

~~~java
for (int value : amounts) {
    System.out.println(value);
}
for (int value : amounts) {
    System.out.println(value);
}
~~~

Creating a Stream from a collection:

~~~java
Stream<Integer> source = amounts.stream();
~~~

This **does not** copy the entire collection into a new result and does not by default execute all transformations. `source` is a **stream object** describing the source and the capability to build a single-pass traversal pipeline.

| Object | What does it conceptually hold? | Can it be reused directly? | When does computation happen? |
|---|---|---|---|
| `List<T>` | Elements in the collection | Usually yes, depending on state/mutability | When collection operations run or it is iterated |
| `Stream<T>` | Source + chain of processing stages | **No**, each stream is single-use | When a terminal operation triggers traversal |
| `Supplier<Stream<T>>` | Function that **creates a new Stream** | Can be called multiple times if source remains valid | Each time a stream is obtained and a terminal runs |
| `List<T>` from `toList()` | Materialized results | Can be read/traversed multiple times | After the terminal `toList` completes |
| `Stream<String>` from `Files.lines` | Text lines + file resource needing closing | **No** | Reads data at terminal; closes resource when done |

**Note on the word "lazy":** a source may do work immediately while **creating** the stream (for example opening a file, initializing a spliterator, validating arguments). Never infer "no I/O or errors happen before terminal." The accurate rule is that **most intermediate operations do not traverse, transform, or consume elements until the terminal operation begins**.

## 2. A pipeline consists of source, intermediate operations, and terminal operation

~~~text
Source                     Intermediate stages                 Terminal
List.of(50,120,200,80) -> filter(x>=100) -> map(x*2) -> sorted() -> toList()
                            lazy             lazy       lazy      executes
~~~

Three groups:

1. **Source:** collection, array, `Stream.of`, `IntStream.range`, `Files.lines`, `Stream.iterate`, `Stream.generate`, custom `Spliterator` source.
2. **Intermediate operations:** `filter`, `map`, `flatMap`, `distinct`, `sorted`, `peek`, `limit`, `skip`, `takeWhile`, `dropWhile`, `mapToInt`, etc. produce a **new Stream** describing the next stage.
3. **Terminal operations:** `toList`, `collect`, `count`, `reduce`, `forEach`, `findFirst`, `anyMatch`, `allMatch`, `noneMatch`, `min`, `max`, `sum` on primitive streams, and several other operators. A terminal operation **initiates pipeline execution when needed** and makes the stream no longer reusable.

Example:

~~~java
List<Integer> amounts = List.of(50, 120, 200, 80);

Stream<Integer> selected = amounts.stream()
        .filter(n -> n >= 100)
        .map(n -> n * 2);

// Up to here, no result List is created and filter/map
// have typically not been called for each n.

List<Integer> result = selected.toList();
// result = [240, 400]
~~~

`selected` is not a lazy list holding `[240,400]`; it is an unconsumed stream. After `selected.toList()`, **`selected` has been used**.

### A source can be a pipeline from another source

~~~java
Stream<Integer> s1 = amounts.stream();
Stream<Integer> s2 = s1.filter(x -> x >= 100);
~~~

`s2` is another stream describing the next stage, but **`s1` has already been linked to build a pipeline**, and `s1` must not be treated as a branch that can continue to be used independently. Do not create two branches by calling `s1.filter(...)` and `s1.map(...)`; reusing an upstream stream can throw `IllegalStateException`.

## 3. Lazy execution: lambdas do not run at declaration time

~~~java
List<Integer> nums = List.of(1, 2, 3);

Stream<Integer> pipeline = nums.stream()
        .filter(n -> {
            System.out.println("filter " + n);
            return n % 2 == 1;
        })
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        });

System.out.println("PIPELINE_READY");
// Neither "filter" nor "map" is printed yet in this example.

List<Integer> result = pipeline.toList();
System.out.println(result);
~~~

Under typical sequential pipeline evaluation, observe:

~~~text
PIPELINE_READY
filter 1
map 1
filter 2
filter 3
map 3
[10, 30]
~~~

From this we conclude:

- Calling `filter(...)` and `map(...)` **has not yet** traversed every element.
- Lambdas are only invoked when the terminal `toList()` requests traversal of the source.
- During execution, stages are typically **fused** per element: filter 1 then transform 1, then move to 2; it does **not** always finish all filtering before doing any mapping.
- An element dropped by filter (2) **does not run map**.
- Without a terminal operation, the result is normally **not computed**.

**Limitation of the example:** `System.out.println` inside a lambda is a side effect for observation. In production, do not rely on **invocation count, invocation order, or every lambda always running** to produce business effects; Stream implementations may optimize and skip unnecessary stages for certain terminal operations.

## 4. Intermediate operations do not materialize data by themselves

Two statements look very similar but have different meanings:

~~~java
Stream<String> normalizedStream = records.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty());

List<String> normalizedList = records.stream()
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();
~~~

**`normalizedStream`:** holds an unmaterialized pipeline; requires a terminal operation to obtain results and can only be consumed once.

**`normalizedList`:** has traversed and produced a result List; can be traversed multiple times and passed to shared downstream steps. `Stream.toList()` returns an **unmodifiable List** (do not assume a specific concrete List implementation).

### "Intermediate returns a Stream" does not mean it is cheap

Some **stateful** intermediate operations must retain data:

| Intermediate | Execution characteristics | Consequence |
|---|---|---|
| `map` | Transforms elements, usually stateless | Can process element by element |
| `filter` | Selects elements, usually stateless | Can drop invalid elements early |
| `flatMap` | Each element produces a substream | Must manage fanout, resources, and order |
| `distinct` | Needs to track seen elements | Can consume substantial memory |
| `sorted` | Needs the full or sufficient set to sort | Can buffer heavily before emitting sorted elements |
| `limit` | Short-circuits once enough elements per encounter order/semantics | Can stop traversal early |
| `skip` | Drops a leading number of elements per semantics | May still have to traverse skipped elements |
| `takeWhile` | Stops on condition in an ordered stream | Suitable for data sorted by threshold |
| `dropWhile` | Drops prefix by condition in an ordered stream | Not a full-dataset filter |

**Lazy does not mean O(1) memory.** A `sorted` over millions of records may need to hold a very large number of elements once the terminal triggers, even though `sorted()` itself immediately returns a Stream object.

## 5. Terminal operations trigger the pipeline but may stop early

For example, suppose you need to check whether **any invalid order exists**, without computing over the whole set:

~~~java
boolean anyInvalid = amounts.stream()
        .peek(x -> System.out.println("inspect " + x))
        .anyMatch(x -> x < 0);
~~~

`anyMatch` is a **short-circuiting terminal**: if it finds a negative element, it does not need to traverse all remaining elements. Conversely, if there is no negative element, a finite stream typically must examine all elements to return `false`.

Notable terminal operations:

| Terminal | Can short-circuit? | Result |
|---|---|---|
| `anyMatch(predicate)` | Yes, when a matching element is found | `boolean` |
| `allMatch(predicate)` | Yes, when a non-matching element is found | `boolean` |
| `noneMatch(predicate)` | Yes, when a matching element is found | `boolean` |
| `findFirst()` | Yes, needs first element per encounter order | `Optional<T>` |
| `findAny()` | Yes, may pick any valid element | `Optional<T>` |
| `limit(n).toList()` | Can stop after n needed elements | `List<T>` |
| `toList()` | Usually needs all elements to be emitted | `List<T>` |
| `collect(...)` | Usually traverses all elements to collect | Collector result |
| `reduce(...)` | Usually traverses enough to aggregate | Value/Optional |
| `count()` | Can optimize without calling every stage | `long` |

**Especially with `count()`:** if the source is a collection with a known size, and intermediate operations are determined not to change the element count, the implementation can know the count **without traversing each element**. Thus `peek` or `map` used solely for logging is not a guarantee that "every record was audited."

### Important example of optimization

~~~java
long count = List.of("A", "B", "C").stream()
        .peek(x -> System.out.println("peek " + x))
        .count();

System.out.println(count);
~~~

Per the Java Stream API specification, size determination can allow `count()` to return `3` **without executing `peek`**. Do not rely on `println` inside `peek` for audit logging or emitting side effects.

## 6. Single-use rule: consumed stream

~~~java
List<Integer> nums = List.of(10, 20, 30);
Stream<Integer> stream = nums.stream();

long count = stream.count();  // first terminal: 3

long sum = stream.mapToInt(Integer::intValue).sum();
// INVALID: the stream has already been consumed.
~~~

With standard implementations, reusing it will throw:

~~~text
java.lang.IllegalStateException:
stream has already been operated upon or closed
~~~

**Do not depend on the exact error message or assume every implementation detects every misuse.** The Stream contract is **non-reusable**; exceptions may be detected depending on implementation and timing, so applications must avoid reuse by design.

### "Consumed" does not require traversing to the end

~~~java
Stream<Integer> s = Stream.of(1, 2, 3);
boolean found = s.anyMatch(x -> x == 1);
~~~

Even if the terminal stops immediately after the first element in a sequential pipeline, `s` **has still been consumed**. Having two remaining elements does not mean the rest can be pulled via `s` like a cursor.

### A terminal returning `Optional` also consumes the stream

~~~java
Stream<String> s = Stream.of("A", "B");
Optional<String> first = s.findFirst();
// Cannot use s.findAny() anymore.
~~~

**The rule applies per `Stream` object**, regardless of how many elements were read, the return value, or whether the output is `Optional.empty()`.

## 7. Use one terminal for multiple aggregates when possible

A familiar mistake:

~~~java
Stream<Order> s = orders.stream();
long count = s.filter(Order::isValid).count();
BigDecimal total = s.filter(Order::isValid)
        .map(Order::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
// Second use of the same s is wrong.
~~~

If the data is small enough and multiple passes are needed, you can materialize a filtered list:

~~~java
List<Order> valid = orders.stream()
        .filter(Order::isValid)
        .toList();

long count = valid.size();
BigDecimal total = valid.stream()
        .map(Order::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Here the two calls to `valid.stream()` create **two distinct streams** from the List, rather than reusing one stream. Trade-off: materializing keeps data in memory and can be costly; weigh this carefully for large datasets.

You can use **one terminal collector** for multiple statistics if types and combining logic allow (illustrated inside a method body, with local `Order` and `Summary` types):

~~~java
record Order(BigDecimal amount, boolean valid) {}
record Summary(long count, BigDecimal total) {}

class SummaryBox {
    long count;
    BigDecimal total = BigDecimal.ZERO;
}

List<Order> orders = List.of(
        new Order(new BigDecimal("100.00"), true),
        new Order(new BigDecimal("20.00"), false),
        new Order(new BigDecimal("30.00"), true));

Summary summary = orders.stream()
        .filter(Order::valid)
        .collect(
                Collector.of(
                        () -> new SummaryBox(),
                        (box, order) -> {
                            box.count++;
                            box.total = box.total.add(order.amount());
                        },
                        (a, b) -> {
                            a.count += b.count;
                            a.total = a.total.add(b.total);
                            return a;
                        },
                        box -> new Summary(box.count, box.total)
                )
        );
~~~

In this illustration, whenever `Collector` needs an accumulator, the supplier creates a new `SummaryBox`; count and total are merged in the combiner. For a standalone Java 17 program with `main`, see Section 9. **Never share a mutable accumulator outside the collector** across multiple streams/threads.

## 8. Creating new Streams properly: collections, factories, and Supplier

The simplest way:

~~~java
List<String> raw = List.of("  VN ", " SG", "VN ");

long n = raw.stream()
        .map(String::trim)
        .filter(x -> !x.isEmpty())
        .count();

List<String> unique = raw.stream()
        .map(String::trim)
        .distinct()
        .toList();
~~~

Each `raw.stream()` is **a new stream**. There is no reuse error.

If you want to reuse a **pipeline description**:

~~~java
Supplier<Stream<String>> normalizedFactory =
        () -> raw.stream()
                .map(String::trim)
                .filter(x -> !x.isEmpty());

long count = normalizedFactory.get().count();
List<String> values = normalizedFactory.get().toList();
~~~

Each `get()` must return a **new object and the source must be re-traversable**. A Supplier that merely stores a previously created stream is **wrong**:

~~~java
Stream<String> shared = raw.stream();

// WRONG: get() always returns the same shared Stream object.
Supplier<Stream<String>> wrong = () -> shared;
~~~

### A Supplier does not automatically create a snapshot

If `raw` is a mutable list and changes between two `get()` calls, the results may differ. A Supplier also cannot recreate records if the source is a socket, an already-advanced consumer log position, or a deleted file.

To replay the exact same data:

- Keep `List.copyOf(...)` or an immutable snapshot whose elements also have controlled immutability.
- Or keep file/object versions, source ranges, and schema/rule/reference versions that can be re-read.
- For event streams, you need the source/log replay mechanism and corresponding checkpoints; **the Java Stream API does not persist data by itself**.


## 9. Java 17: standalone program demonstrating lazy and one-shot

Save as `LazySingleUseDemo.java`. The example separates observing lambda order from business aggregation via a collector.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collector;
import java.util.stream.Stream;

public final class LazySingleUseDemo {
    record Order(String eventId, BigDecimal amount, boolean valid) {}
    record Summary(long count, BigDecimal total) {}

    static final class Box {
        long count;
        BigDecimal total = BigDecimal.ZERO;

        void accept(Order order) {
            count++;
            total = total.add(order.amount());
        }
        Box combine(Box other) {
            count += other.count;
            total = total.add(other.total);
            return this;
        }
        Summary finish() { return new Summary(count, total); }
    }

    public static void main(String[] args) {
        List<String> trace = new ArrayList<>();
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
                .filter(n -> {
                    trace.add("F" + n);
                    return n % 2 == 1;
                })
                .map(n -> {
                    trace.add("M" + n);
                    return n * 10;
                });

        System.out.println("BEFORE=" + trace.size());
        System.out.println("RESULT=" + pipeline.toList());
        System.out.println("TRACE=" + trace);

        Stream<Integer> once = Stream.of(5, 10, 15);
        long count = once.count();
        boolean rejected = false;
        try {
            once.mapToInt(Integer::intValue).sum();
        } catch (IllegalStateException expected) {
            rejected = true;
        }
        System.out.println("COUNT=" + count);
        System.out.println("REUSE_REJECTED=" + rejected);

        List<String> source = List.of(" VN ", "SG", "VN");
        Supplier<Stream<String>> factory =
                () -> source.stream().map(String::trim);
        System.out.println("UNIQUE_COUNT="
                + factory.get().distinct().count());
        System.out.println("UNIQUE="
                + factory.get().distinct().toList());

        List<Order> orders = List.of(
                new Order("E1", new BigDecimal("200.00"), true),
                new Order("E2", new BigDecimal("120.00"), false),
                new Order("E3", new BigDecimal("125.00"), true));

        Summary summary = orders.stream()
                .filter(Order::valid)
                .collect(Collector.of(
                        Box::new, Box::accept,
                        Box::combine, Box::finish));
        System.out.println("SUMMARY=" + summary);
    }
}
~~~

Output with sequential pipeline:

~~~text
BEFORE=0
RESULT=[10, 30]
TRACE=[F1, M1, F2, F3, M3]
COUNT=3
REUSE_REJECTED=true
UNIQUE_COUNT=2
UNIQUE=[VN, SG]
SUMMARY=Summary[count=2, total=325.00]
~~~

- `BEFORE=0` proves lambdas have not run merely by declaring `filter/map`.
- `toList` executes the pipeline element by element; 2 is filtered out so it is not mapped.
- Stream `once` was consumed by the terminal `count`; the code catches `IllegalStateException` from the standard Java implementation when attempting reuse.
- Each `factory.get()` creates a separate Stream from the unmodifiable List.
- `Collector.of` creates a dedicated accumulator from `Box::new` and uses the combiner to merge partials if execution requires it. Never share a global `Box` across multiple threads.
- `BigDecimal` enables decimal monetary math; production still needs currency rules, scale/rounding, refunds, validation, and dedup.
- The example operates within a single JVM, without checkpoints or durable sinks.

## 10. Re-readable sources and single-pass sources

| Source | Can another Stream with the same data be created? |
|---|---|
| `List.copyOf(input)` with immutable elements | Yes, call a new `list.stream()`; must ensure elements do not mutate |
| Mutable List | New stream can be created, but data may have changed |
| Immutable file by object version | Yes if the file/version still exists and a new stream is opened |
| DB query | Can re-query, but snapshot differs unless transaction/version is pinned |
| Socket or HTTP response body | Usually single-read; must buffer/store or re-call the source |
| Broker consumer | Replaying requires seek/restore per log/offset contract |
| Random/time-based Supplier | Each call may yield new data |

**Creating a new Stream object** and **reproducing the exact previous dataset** are two different things. If business logic requires recomputing results after an error, you must preserve the snapshot/raw input, schema/rule/reference versions, and source positions per contract.

### An already-linked upstream Stream is not a reusable branch

~~~java
Stream<Integer> root = List.of(1, 2, 3).stream();
Stream<Integer> evens = root.filter(n -> n % 2 == 0);

// Wrong: root is already linked to the evens pipeline.
Stream<Integer> doubled = root.map(n -> n * 2);
~~~

Use a re-traversable source:

~~~java
List<Integer> data = List.of(1, 2, 3);
List<Integer> evens = data.stream()
        .filter(n -> n % 2 == 0).toList();
List<Integer> doubled = data.stream()
        .map(n -> n * 2).toList();
~~~

Stream has no `reset` or `clone` method. The terminals `iterator()` and `spliterator()` also **consume the Stream object**; after obtaining an iterator, you cannot call `toList` on that same stream.

## 11. Resource-backed Streams must be closed

For `List.stream()`, closing is usually not needed to release external resources. But `Files.lines` holds a file handle and **must be closed**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

Path path = Path.of("data", "events.txt");
try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    List<String> normalized = lines
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .toList();
    System.out.println(normalized.size());
}
~~~

The snippet assumes the file exists; no file is generated in this guide. **Terminal operations do not automatically call `close()`** on every stream. Try-with-resources closes even when the terminal throws an exception.

### Wrong: letting a stream depend on an already-closed resource

~~~java
Stream<String> escaped;
try (Stream<String> lines = Files.lines(path)) {
    escaped = lines.filter(s -> !s.isEmpty());
}
return escaped.toList();  // file is already closed
~~~

Execute the terminal operation **inside** the scope owning the resource, or explicitly transfer stream ownership and closing responsibility to the caller.

`onClose` lets you register close handlers, but handlers run when `close` is called, **not** automatically because a terminal finished.

~~~java
Stream<String> s = Stream.of("A", "B")
        .onClose(() -> System.out.println("closed"));
s.toList();
s.close(); // invokes close handler
~~~

## 12. Exceptions in lazy pipelines appear at execution time

~~~java
Stream<Integer> parsed =
        List.of("10", "20", "oops").stream()
                .map(Integer::parseInt);

// Strings are not parsed here yet.
int sum = parsed.mapToInt(Integer::intValue).sum();
// NumberFormatException occurs when terminal hits "oops".
~~~

This affects error handling:

1. "Pipeline created successfully" **does not** prove the data is valid.
2. Parser, I/O, or lambda errors can surface inside terminal `collect/toList/reduce`.
3. If partial writes were sent to a sink, retries need idempotency so duplicates are not created.
4. After a failed terminal, **do not reuse the old Stream**; recover from the source/snapshot.
5. For file-backed streams, close resources in `finally`/try-with-resources.
6. Do not turn every exception into a default value 0 or silently drop records.

A usable data design:

~~~java
record ParseResult(
        String raw, Integer value, String errorCode) {}

static ParseResult parse(String raw) {
    try {
        return new ParseResult(raw,
                Integer.valueOf(raw), null);
    } catch (NumberFormatException e) {
        return new ParseResult(raw, null, "INVALID_INTEGER");
    }
}
~~~

After mapping to `ParseResult`, materialize or use a collector to classify into accepted and failed per contract. If errors must go to a DLQ, you need a **durable failure envelope** with source identity, error reason, and appropriate checkpoint/ACK. `peek` writing to an external List does not guarantee recording every failure.

## 13. Short-circuiting depends on stage order

~~~java
List<Integer> a = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .filter(n -> n % 2 == 0)
        .toList();
// [2, 4]

List<Integer> b = Stream.iterate(1, n -> n + 1)
        .filter(n -> n % 2 == 0)
        .limit(5)
        .toList();
// [2, 4, 6, 8, 10]
~~~

`limit(5)` **before filter** takes the first five elements of the source, then filters; `limit(5)` **after filter** takes the first five elements that pass the filter. Both terminate because enough elements are obtained.

With an unbounded source:

~~~java
List<Integer> ten = Stream.iterate(1, n -> n + 1)
        .limit(10)
        .toList();
~~~

This is finite. However, calling `sorted()` on an unbounded stream and then `limit(10)` may never produce a result because `sorted` may need the entire source. Similarly, a `filter` that never matches followed by `findFirst` may never terminate.

### `takeWhile` is not `filter`

~~~java
List<Integer> xs = List.of(1, 2, 5, 3, 4);

System.out.println(xs.stream()
        .takeWhile(n -> n < 4).toList());  // [1, 2]
System.out.println(xs.stream()
        .filter(n -> n < 4).toList());     // [1, 2, 3]
~~~

In an ordered stream, `takeWhile` takes the contiguous prefix and stops immediately upon hitting 5; it does not look for later matching values. If slicing input by event time, you must prove the source **is sorted in the right order**; with late events, using `takeWhile` can drop later valid records.

## 14. `peek` and side effects are not guaranteed to run for every record

~~~java
AtomicInteger observed = new AtomicInteger();
long count = records.stream()
        .peek(r -> observed.incrementAndGet())
        .count();
~~~

`observed.get()==count` is not guaranteed: the engine can optimize `count()` without traversing the `peek` stage if the element count is known and the pipeline does not change cardinality.

Rules:

- `peek` is suitable for observation/debugging, **not for business commits**.
- Lambdas in `filter/map` should be **stateless** and **non-interfering**.
- `anyMatch/findFirst/limit` can skip remaining elements via short-circuiting.
- `parallelStream` can change the order and thread invoking lambdas.
- Modifying the source collection while a stream is traversing it violates non-interference.

Wrong example:

~~~java
List<Integer> xs = new ArrayList<>(List.of(1, 2, 3));
xs.stream()
        .peek(n -> xs.add(n * 10))
        .forEach(System.out::println);
~~~

This can throw `ConcurrentModificationException` or behave unreliably. To fan out/transform, use `flatMap/map` and collect into a **new result** or a clearly designed stateful processing stage.

## 15. Parallel Streams are still lazy and one-shot

~~~java
Stream<Integer> parallel = numbers.parallelStream();

List<Integer> doubled = parallel
        .filter(n -> n > 0)
        .map(n -> n * 2)
        .toList();

// Wrong: parallel.count() after terminal.
~~~

- Intermediate operations remain lazy; the terminal still triggers execution.
- The Stream is still consumed **once**.
- Element operations may run across multiple threads, with no guarantee on timing/order of side effects.
- `forEach` does not guarantee encounter order; `forEachOrdered` enforces order more strictly at possible synchronization/performance cost.
- `findAny` may pick any element; `findFirst` enforces encounter order if the stream is ordered.
- `limit/skip` on parallel ordered streams can be more expensive due to prefix coordination.
- Do not mutate an external shared `ArrayList/HashMap` from unsynchronized lambdas.

Wrong:

~~~java
List<Integer> out = new ArrayList<>();
numbers.parallelStream().forEach(out::add);
~~~

Better:

~~~java
List<Integer> out = numbers.parallelStream().toList();
~~~

`parallelStream` utilizes parallelism within the **current JVM**; it does not provide distributed partitions, state checkpoints, or broker replay. Collectors must obey combiner and associativity laws to run safely in parallel.

## 16. Lazy does not mean memory is always small

Stateful intermediate operations:

| Stage | Resource/risk when terminal runs |
|---|---|
| `map/filter` | Usually per-element; lambdas can still be CPU/I/O expensive |
| `flatMap` | Fanout can make output volume much larger than input |
| `distinct` | Tracks seen elements; can consume significant memory |
| `sorted` | May need to buffer/sort the entire dataset |
| `limit` | Can stop early, but does not eliminate buffering in preceding stages |
| `takeWhile` | Stops on prefix in ordered stream; wrong if input is unsorted |
| `groupingBy` collector | Builds a Map by key/group count; no automatic memory bound |
| `reduce` | Can keep small state with an appropriate accumulator |

Example:

~~~java
List<Order> top10 = orders.stream()
        .sorted(Comparator.comparing(
                Order::amount).reversed())
        .limit(10)
        .toList();
~~~

Do not assume the pipeline uses O(10) RAM, because `sorted` may need to hold every record before picking top 10. For very large inputs, consider a **bounded top-K heap**, external sort, or an engine supporting spill/backpressure.

### Total pipeline resources

~~~text
retainedMemory =
    intermediate buffers
  + parser/decode allocations
  + dedup/grouping state
  + downstream queues/in-flight
  + sink staging/retries
  + runtime overhead
~~~

A syntactically short pipeline can still cause OOM with unbounded sources, large fanout, or holding all keys.


## 17. All terminal operations render a Stream object non-reusable

Many people remember only `toList` or `collect` as terminal and mistakenly think `count`, `forEach`, or `iterator` do not "really use up" the stream. That is false.

| Terminal call | Purpose | Is Stream reusable? |
|---|---|---|
| `s.toList()` | Creates an unmodifiable List directly | **No** |
| `s.collect(collector)` | Produces collector result | **No** |
| `s.count()` | Counts elements | **No** |
| `s.findFirst()` | Gets first element if present | **No** |
| `s.findAny()` | Gets an element if present | **No** |
| `s.anyMatch(p)` | Checks if any element matches | **No** |
| `s.allMatch(p)` | Checks if all elements match | **No** |
| `s.noneMatch(p)` | Checks if no element matches | **No** |
| `s.reduce(...)` | Folds results | **No** |
| `s.min/max(comparator)` | Finds extremum | **No** |
| `s.forEach(action)` | Traverses to execute action | **No** |
| `s.forEachOrdered(action)` | Traverses in appropriate order | **No** |
| `s.toArray()` | Creates an array | **No** |
| `s.iterator()` | Obtains an iterator from stream | **No** |
| `s.spliterator()` | Obtains a spliterator from stream | **No** |

### Empty streams are also single-use

~~~java
Stream<String> empty = Stream.empty();
long n = empty.count(); // 0

// Cannot continue using empty.toList() even though n = 0.
~~~

If a terminal returns an empty result, that does not mean the Stream "did not run." Element count is **unrelated** to consumed state.

### Terminal results can be used multiple times

~~~java
List<Integer> result = source.stream()
        .map(x -> x * 2)
        .toList();

System.out.println(result.size());
System.out.println(result);
System.out.println(result.stream().count());
~~~

Here **`result` is a List**; two direct reads and `result.stream()` creating a fresh stream cause no reuse error.

## 18. `Stream.toList` and `Collectors.toList` differ in mutability contract

In Java 17:

~~~java
List<String> a = Stream.of("A", "B").toList();
// a is an unmodifiable List per Stream.toList() contract

List<String> b = Stream.of("A", "B")
        .collect(Collectors.toList());
// Do not rely on the concrete type or mutability
// of the List returned by Collectors.toList().
~~~

**Do not assume** `Collectors.toList()` always returns an `ArrayList` or always allows adding elements per the API contract. If you specifically need a modifiable List:

~~~java
List<String> modifiable = Stream.of("A", "B")
        .collect(Collectors.toCollection(ArrayList::new));
modifiable.add("C");
~~~

If you want to avoid unnecessary copying, do not materialize just to create two reports that can be computed with a single collector. If multiple passes are needed, materializing is a clear choice, balanced against memory budget.

### Nulls and Streams

A `Stream` can carry `null` elements depending on its source. `map(String::trim)` will throw `NullPointerException` **when the terminal traverses to the null element**. A transparent approach:

~~~java
List<String> safe = raw.stream()
        .filter(Objects::nonNull)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();
~~~

Putting `filter(Objects::nonNull)` before `map(String::trim)` is crucial. If a missing/null record is a **data error requiring audit**, do not silently drop nulls without recording a reason; use an explicit validation outcome type, then split accepted/quarantine in a controlled step.

**Do not confuse `Stream.empty()` with `null`:** an empty stream is a valid source with zero elements; a `null` value may be a payload requiring handling per contract. `Stream.ofNullable(x)` turns a nullable element into an empty or single-element stream, but should only be used when business rules permit dropping nulls.

## 19. DATA_PROCESSING: from Collections pipelines to batch processing

A reporting batch requires:

~~~text
Immutable input snapshot
   -> decode/validate
   -> normalize
   -> dedup
   -> filter
   -> join/enrich
   -> group/aggregate
   -> output validation
   -> atomic publish
~~~

The Java Stream API is a way to express **computation steps over a traversable set**. It does not decide:

- Is the input snapshot frozen and complete?
- At what scope are event IDs deduplicated?
- Is reference data joined by event time or processing time?
- How is output written transactionally/idempotently?
- When a partial task fails, from which source can it retry?
- Can results be published when a partition has not completed?

### Example: declaring a pipeline does not mean input is processed

~~~java
Stream<Fact> valid = facts.stream()
        .filter(Fact::valid)
        .map(Fact::normalized);

// Wrong if marking job "COMPLETED" here:
// terminal has not run, nor have results been committed.

List<Fact> snapshotResult = valid.toList();
~~~

Additional validation and transactional publication at the application layer are required. `toList` only proves the pipeline created a List from the data read in the JVM; it **does not** prove durable sink writes or accurate source offset advancement.

### What to do when multiple computations are needed?

Suppose you need both valid record count and total amount. You can:

- Create **two new streams** from an immutable snapshot when data is small.
- Use **one collector** returning both count and sum, with a valid accumulator/combiner.
- Materialize `List<Fact> validFacts` and reuse it, if within memory budget.
- For large batches, aggregate locally per chunk and merge globally, with each chunk having a stable ID; reconcile results before publishing.

Which approach to choose depends on **source size, number of passes required, state, and replayability**, not just shortest syntax.

## 20. Java Stream is not a continuous event-streaming system

Similar names, different boundaries:

| Java `Stream<T>` | Event streaming platform |
|---|---|
| An element-traversal pipeline inside an application | Continuous data ingestion system |
| Each stream object is used once | Log sources can be re-consumed by offset within retention |
| Terminal triggers traversal | Consumers/publishers run with long-lived lifecycles |
| No built-in durable checkpoint | Brokers/engines have checkpoint/restore protocols |
| No event-time watermarks | Streaming engines can support event-time/windows |
| No default exactly-once side effects | Requires sink/state transactions, idempotency, and protocols |
| Intra-JVM parallelism | Can span multiple partitions/tasks/nodes |
| No default end-to-end backpressure | Streaming engines have demand/credits/queues depending on system |

You can use Java Stream **inside a micro-batch**, e.g., processing a `List<Event>` fetched in one poll:

~~~java
List<Normalized> batchResult = batch.stream()
        .filter(Event::isAcceptable)
        .map(Event::normalize)
        .toList();
~~~

However, the source checkpoint must advance only after output has committed per policy, not when `toList` finishes in RAM. If a micro-batch is replayed, the sink needs idempotent result keys. If events arrive late, window decisions are applied by event time and allowed lateness outside the Stream API.

### Do not treat a Stream as a forever-lived broker consumer

~~~java
Stream<Event> events = consumer.fetchOnce().stream();
long processed = events.count();

// Cannot reuse events on the next loop iteration to process new data.
~~~

Instead, each fetch/micro-batch creates a **new stream**, while durable source offsets, state, and result publication are managed by a dedicated connector/processor.

## 21. Lazy pipelines and error recovery: single-pass execution without checkpoints

If a pipeline calls `forEach` to write records one by one to a DB:

~~~java
events.stream()
        .filter(Event::valid)
        .map(Event::normalize)
        .forEach(sink::insert);
~~~

What happens if `sink.insert` succeeds for 100 records and fails on record 101?

- The terminal throws an exception, yet 100 side effects may already have occurred.
- The `Stream` is already consumed; you cannot "call `forEach` again" to resume from record 101.
- Creating a new stream from the start and re-running may insert the first 100 records twice.
- `forEach` does not create a transaction over the whole dataset.
- With parallel Streams, commit order may differ from encounter order.

### Designing recovery at the business layer

1. **Identify replay sources:** input snapshot and rule/decoder/reference versions.
2. **Write output with idempotency keys:** `(tenantId,eventId,ruleRevision)` or an appropriate result identity.
3. **Define commit frontier:** advance the source checkpoint only when contiguous required records have durable outcomes or have been durably routed.
4. **Stage/transact writes:** batches can finalize partials and then atomically publish.
5. **Reconcile:** source records, accepted, filtered, quarantined, and sink committed at grain.
6. **On error:** create a **new Stream** from a re-readable source/snapshot, never reuse the old object.

**A successful terminal operation does not equal exactly-once effects**, and a failed terminal does not guarantee all side effects were rolled back.

## 22. Lazy execution and observation/testing must be separated

Unsafe debugging habit:

~~~java
Stream<Fact> pipeline = facts.stream()
        .peek(f -> audit.send("seen", f.id()))
        .filter(Fact::valid);

long resultCount = pipeline.count();
~~~

`peek` calls may be skipped due to optimizations/short-circuiting, causing incomplete audits. It also introduces a network side effect tied to terminal timing. If a network error occurs, it can fail the computation itself.

Instead:

- Use a `ValidationOutcome` value carrying accepted status/failure reason as **data**.
- Place sink/audit services after processing steps with **commit receipts**.
- When debugging, treat log instrumentation as non-authoritative rather than sole proof of results.
- Test **actual terminal outputs** and reconciliation, not just how many times a lambda ran.
- Distinguish records read from source, records processed, records committed, and records quarantined.
- Never use `peek` to update checkpoints/offsets or write to a business table.

### Properly testing laziness

~~~java
List<Integer> trace = new ArrayList<>();

Stream<Integer> s = List.of(1, 2).stream()
        .map(n -> {
            trace.add(n);
            return n * 10;
        });

assert trace.isEmpty();
assert s.toList().equals(List.of(10, 20));
assert trace.equals(List.of(1, 2));
~~~

This is **a small test scenario, a sequential pipeline with terminal `toList`**. Do not generalize that every intermediate action is forced to run for every terminal, especially `count` which may optimize away traversal. In production code, focus on pure functions and terminal outputs rather than debug side-effect ordering.

## 23. Placing computations at the right boundaries

### Pure transformations

~~~java
List<Normalized> output = input.stream()
        .map(this::normalize)
        .filter(this::isEligible)
        .toList();
~~~

If `normalize` is pure and deterministic for the same input/rules, creating a new stream from immutable input yields equivalent results. When joining external lookups or reading clocks, pin dependencies if replayability is required.

### Stateful aggregation

~~~java
Map<String, BigDecimal> totals = facts.stream()
        .collect(Collectors.groupingBy(
                Fact::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        Fact::amount,
                        BigDecimal::add)));
~~~

This is a **terminal collector**. Afterward, you have a `Map` with results, and the input stream can no longer be reused. If distinctness/ordering/windowing is part of the contract, add proper logic; `groupingBy` does not automatically deduplicate events or preserve group order.

### External publication

~~~text
List/Map in memory
   -> verify expected counts / business invariants
   -> stage result with runId and version
   -> commit immutable output
   -> update publication pointer atomically
   -> only then report durable completion
~~~

Do not "publish" merely because a Stream variable was declared. When using **parallelStream**, checkpoint/sink atomicity remains the application/engine's responsibility.

## 24. Test matrix for lazy and single-use Streams

| Test case | Setup | Expectation |
|---|---|---|
| No terminal | Only call `filter/map` | Lambdas do not traverse elements in sample pipeline |
| Terminal `toList` | Sequential `filter/map/toList` | Correct result, stages execute |
| After `count` | Call `map` next on same stream | Violates one-shot; implementation usually throws `IllegalStateException` |
| After `findFirst` | Call `toList` on same stream | Invalid even though only one element taken |
| Empty stream | `Stream.empty().count()` then reuse | Still cannot be reused |
| Two branches from upstream | `root.filter` then `root.map` | Linked/consumed violation |
| Two streams from one List | Call `list.stream()` twice | Valid |
| Fresh-creating Supplier | Call `supplier.get()` twice | Two separate pipelines from same snapshot |
| Shared-returning Supplier | `() -> sameStream` | Second call fails reuse |
| Mutated source List | Mutate between two `get()` calls | Results may differ; not true replay |
| Mutable elements | `List.copyOf` containing mutable POJOs | Element state can still change |
| `count` + `peek` | Sized source | Do not rely on `peek` side effects |
| `anyMatch` | Early match present | Does not need to traverse later elements |
| Parallel `findAny` | Ordered source | Do not expect always the first element |
| `takeWhile` | `[1,2,5,3,4]` | Prefix `[1,2]` |
| `filter` | `[1,2,5,3,4]` condition `n<4` | `[1,2,3]` |
| `limit` before filter | `[1..]` limit 5 then even | `[2,4]` |
| `limit` after filter | `[1..]` even then limit 5 | `[2,4,6,8,10]` |
| `sorted` unbounded source | `sorted().limit(10)` | No guarantee of termination or bounded memory |
| Large cardinality `distinct` | Many distinct keys | Control memory; do not assume O(1) |
| Null source element | `map(String::trim)` on null | Fails at traversal; requires null policy |
| Parser error | `map(parseInt)` with "oops" | Terminal throws error, not at stage creation |
| Resource closing | `Files.lines` in try | File closed even if terminal throws |
| Stream escaping try | Return stream after source closed | Invalid resource lifecycle |
| `onClose` | Stream with handler, terminal only | Handler not assumed to have run |
| Shared mutable list | `parallel().forEach(list::add)` | Race/risk; use collector |
| Parallel ordering | Parallel `forEach` | Do not rely on order |
| Count+sum collector | Single terminal `Collector.of` | Count=2, total=325.00 in demo |
| `toList` mutability | `result.add(...)` | Throws `UnsupportedOperationException` |
| `Collectors.toList` | Need guaranteed mutable List | Use `toCollection(ArrayList::new)` |
| Empty batch source | `List.of().stream().toList()` | Valid empty result |
| Replay after sink failure | Terminal writes partial then fails | Do not reuse; reread source + idempotent sink |
| Duplicate event | Input has two attempts same ID | Dedup by business identity, not stream instance |
| Source offsets | Read broker then call terminal | Checkpoint does not advance just from terminal |
| File modified | Supplier reopens same path | Detect differing snapshot/version; do not assume same input |
| Java demo | `LazySingleUseDemo` | Demo output and reuse rejection succeed |

### Test categories

- **Unit:** pure map/filter/normalize functions on small inputs.
- **Property-based:** with an immutable snapshot, equivalent business output under same rules when run with a new stream.
- **Resource:** count open file handles/closes, inject exceptions, and verify cleanup.
- **Failure injection:** partial sink writes then crash; replay must not double count.
- **Performance:** RAM usage of `distinct/sorted/groupingBy` at high key cardinality.
- **Concurrency:** correct parallel output without relying on `println` order.
- **Integration:** consistent source snapshot/offset, DLQ, sink commit, and report publication.

## 25. Common mistakes

1. **Assuming `filter` runs immediately when called.** Lambdas generally do not execute before the terminal.
2. **Using the same Stream for count then sum.** A Stream is single-use.
3. **Thinking an empty stream can be reused.** Empty terminals also consume the stream.
4. **Thinking `findFirst` only takes one item so the stream isn't consumed.** Short-circuit terminals are still terminals.
5. **Creating two branches from the same upstream.** The upstream is already linked to the downstream pipeline.
6. **Keeping a `Supplier` that returns a shared stream.** The Supplier must create a new stream each time.
7. **Calling `source.stream()` twice and assuming input is identical.** Mutable sources can change.
8. **Confusing `List.copyOf` with deep copy.** Element objects can still be mutable.
9. **Assuming `count` always calls every `peek`.** The engine can optimize away traversal.
10. **Using `peek` to write audit/ACK/sink.** Side effects may be skipped or incomplete.
11. **Treating `forEach` as a transaction.** Outputs before an error may already be written.
12. **Not closing `Files.lines`.** File handles can leak.
13. **Letting a lazy stream escape a try block after closing the source.** Reading afterward is invalid.
14. **Retrying terminal on the same Stream after an exception.** Already consumed; must create a new one from source.
15. **Thinking lazy means O(1) RAM.** `sorted/distinct/groupingBy` can hold substantial state.
16. **Putting `limit` after `sorted` on an unbounded source.** May never terminate.
17. **Confusing `takeWhile` with `filter`.** Prefix differs from whole-dataset filtering.
18. **Relying on side-effect ordering in `parallelStream`.** It can be nondeterministic.
19. **Using a shared mutable `ArrayList` in parallel `forEach`.** Causes data races.
20. **Not clarifying null/missing policy.** Nulls cause late errors or unexplained drops.
21. **Assuming `Stream.toList` returns a mutable `ArrayList`.** Java 17 returns an unmodifiable List.
22. **Assuming `Collectors.toList` is always mutable.** API makes no concrete mutability guarantee.
23. **Treating Java Stream as a distributed event stream.** It lacks broker offsets/checkpoints.
24. **Marking job COMPLETED just because the pipeline was declared.** No terminal/commit has run.
25. **Reporting output durable just because `toList` finished.** Not yet safely written to sink.
26. **Trying to rewind a Stream instead of designing source replay.** There is no `reset()`.
27. **Not pinning rules/reference for replay.** Creating a new Stream may yield different results.
28. **Using `double` and unguarded reductions for money.** Prone to precision errors.
29. **Putting the entire dataset into `toList` without a memory budget.** Risks OOM.
30. **Measuring performance solely by lines of code/stages.** Bottlenecks lie in I/O, state, fanout, and downstream.

## 26. Checklist for proper lazy and one-shot Stream usage

- [ ] Distinguish **source collection**, **Stream pipeline**, and **materialized result**.
- [ ] Remember intermediate operations are mostly **lazy**; the terminal operation triggers traversal.
- [ ] Each Stream object goes through **one pipeline and one terminal usage** per contract.
- [ ] Do not reuse an upstream after linking it to a downstream.
- [ ] Do not reuse a stream after `count/findFirst/anyMatch/toList/iterator`.
- [ ] When multiple results are needed, choose **creating a new stream**, **a single collector**, or **materializing a snapshot**.
- [ ] If using `Supplier<Stream<T>>`, ensure each `get()` creates a new stream from a valid source.
- [ ] For deterministic replay, explicitly pin source and rule/reference/code versions.
- [ ] Do not treat creating a new stream as proof of identical data for mutable/live sources.
- [ ] Prefer pure, stateless, non-interfering lambdas for `map/filter`.
- [ ] Do not use `peek` for audits, checkpoints, or mandatory side effects.
- [ ] Do not assume every lambda runs when terminals optimize or short-circuit.
- [ ] Verify the order of `filter/limit/skip/takeWhile/sorted` against the business contract.
- [ ] For infinite sources, ensure an actual stopping condition or short-circuit.
- [ ] For `Files.lines`/file-backed streams, use **try-with-resources** in the right scope.
- [ ] Do not let lazy streams escape the scope of closed resources.
- [ ] Handle exceptions thrown **at the terminal**, not only at pipeline creation time.
- [ ] Define null/invalid schema policies, failure identity, and side outputs where needed.
- [ ] Parallel Streams must not write to unsynchronized shared mutable state.
- [ ] Collectors must have correct supplier/accumulator/combiner and associative merge functions.
- [ ] Evaluate memory usage of `distinct/sorted/groupingBy` and `flatMap` fanout.
- [ ] Enforce quotas/in-flight limits/backpressure when reading large or long-running sources.
- [ ] Batches publish only after full input processing and safe output/sink commit.
- [ ] For real streaming, source offsets, event time, watermarks, and checkpoints live outside the Stream API.
- [ ] For replay after failure, use a **new stream from a re-readable source**, idempotent sinks, and reconciliation.
- [ ] Include tests for laziness, one-shot, short-circuit, resource closing, nulls, exceptions, and parallel operations.
- [ ] Do not equate `Stream.toList` in RAM with durable result publication.

**Remember:** The Java Stream API describes a **lazy** processing path: most `filter/map/flatMap/distinct/sorted` stages do not process data when declared, waiting until a **terminal operation** demands execution. Once a `Stream` object is **linked into a pipeline or consumed/closed**, it cannot be run a second time. In **DATA_PROCESSING**, to compute multiple results or reprocess after failure, create a **new stream from an appropriate source**, materialize deliberately, or use a single-pass collector; at the same time, manage **file resources, state, replayable sources, checkpoints, and sink commits** at the right system layer rather than attributing guarantees to Java Stream that it does not provide.

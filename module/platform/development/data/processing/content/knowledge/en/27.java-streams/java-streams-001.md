# Sources, Intermediate Operations, and Terminal Operations

> **Chapter:** Java Stream  
> **Module:** DATA_PROCESSING  
> **Language:** Java 17  
> **Focus:** Master the structure of a Stream pipeline from data source, through intermediate operations, to the terminal operation; understand when data is actually traversed, which results are produced, and the conditions for accurate data processing.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the three conceptually required components of a Java Stream pipeline: **source**, **intermediate operations**, and **terminal operation**.
2. Create Streams from `Collection`, `Arrays`, `Stream.of`, `Stream.empty`, `Stream.ofNullable`, `IntStream.range`, `Stream.iterate`, `Stream.generate`, and I/O sources; determine when a source requires **resource closing**.
3. Distinguish **lazy** from **eager**, knowing that calling `filter`/`map` usually only builds the pipeline while a terminal operation triggers traversal when needed.
4. Correctly use `filter`, `map`, `mapToLong`, `flatMap`, `distinct`, `sorted`, `skip`, `limit`, `takeWhile`, and `dropWhile`, and identify operations that maintain state or depend on encounter order.
5. Choose the appropriate terminal operation: `toList`, `collect`, `reduce`, `count`, `min`, `max`, `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, `forEach`.
6. Use Java Collections and the Stream API to compute grouped reports; reconcile **received record count, accepted, rejected, invalid, total amount, partitions, and classification labels**.
7. Avoid common mistakes: **reusing a Stream after a terminal operation**, mutating the source during traversal, side effects in lambdas, and relying on `peek`, `findAny`, or implicit ordering.
8. Explain why the **Java Stream API is not synonymous with a streaming engine**; choose how to apply it in batch, within individual micro-batches, and in pipelines with state/checkpoint/backpressure.

## 1. How do Streams help describe data processing?

Suppose an application receives a list of transactions and needs to:

- Remove invalid records.
- Keep only accepted transactions.
- Normalize data into a reporting model.
- Group by region and sum totals using `long`.
- Take the top three transactions by value.

With a `for` loop, you might write these steps using multiple intermediate lists and counter variables. Java Streams provide a way to express **a flow of transformations** over elements:

~~~java
record Order(String sku, long amountVnd, String status) {}
List<Order> orders = List.of(
    new Order("PEN", 120L, "ACCEPT"),
    new Order("BOOK", -5L, "REJECT"));

List<Order> accepted = orders.stream()
    .filter(order -> order.amountVnd() > 0L)
    .filter(order -> "ACCEPT".equals(order.status()))
    .toList();
~~~

In the snippet above:

| Component | Role |
| --- | --- |
| `orders.stream()` | **Source**: creates a Stream traversing elements of `orders` |
| First `.filter(...)` | **Intermediate**: selects orders with positive amounts |
| Second `.filter(...)` | **Intermediate**: takes only accepted orders |
| `.toList()` | **Terminal**: collects selected elements into a list |

It is `.toList()` that requests the needed elements to be produced and passed through the chained operations. If `.toList()` is omitted and there is no other terminal operation, the two `filter` calls **have not yet transformed the source list**.

**Key point:** `java.util.stream.Stream` is not a container holding all elements upfront. It is a **description of how elements are traversed and processed** from a source as a pipeline, with constraints on execution timing and single-use semantics.

### 1.1. Place of the Stream API in DATA_PROCESSING

In the **DATA_PROCESSING** module, Java Collections and the Stream API support:

~~~mermaid
flowchart LR
    S["Source: List / Set / file / range"] --> F["Intermediate: filter"]
    F --> M["Intermediate: map / flatMap"]
    M --> G["Intermediate: distinct / sorted / limit"]
    G --> T["Terminal: collect / reduce / count"]
    T --> O["Result: report / metric / state"]
~~~

The Stream API is convenient for writing **transformation, filtering, simple joins, grouping, and aggregation steps**. However, an operational system still needs to define **batch boundaries, event time, dedup, checkpoints, errors, resources, and source/sink commits**—none of those contracts can be replaced by a `.stream().filter(...).collect(...)` chain.

## 2. General Structure: source → intermediate → terminal

A pipeline typically takes the form:

~~~java
Result result = source.stream()
    .filter(predicate)
    .map(transformer)
    .collect(collector);
~~~

Terminology:

- **Source:** where elements are drawn for traversal; e.g., `List`, `Set`, arrays, integer ranges, text files.
- **Intermediate operation:** returns a new Stream representing the next processing step, such as `filter`, `map`, `sorted`.
- **Terminal operation:** requests a result or side effect from the pipeline, such as `toList`, `count`, `collect`, `forEach`; typically triggers traversal.

A Stream pipeline has **one source, zero or more intermediate operations, and one terminal operation**. A source does not have to be a pre-existing list; it can generate elements on demand.

### 2.1. Classifying operations properly

| Call | Category | Return type | Meaning |
| --- | --- | --- | --- |
| `orders.stream()` | Source | `Stream<Order>` | Starts the pipeline |
| `Stream.of("a","b")` | Source | `Stream<String>` | Stream from given elements |
| `.filter(p)` | Intermediate | `Stream<T>` | Keeps elements matching condition |
| `.map(f)` | Intermediate | `Stream<R>` | Transforms each element |
| `.flatMap(f)` | Intermediate | `Stream<R>` | One element produces 0..n elements |
| `.distinct()` | Intermediate | `Stream<T>` | Removes duplicates by `equals` |
| `.sorted(...)` | Intermediate | `Stream<T>` | Sorts by comparator |
| `.limit(n)` | Intermediate | `Stream<T>` | Keeps at most the first n elements |
| `.mapToLong(f)` | Intermediate | `LongStream` | Maps to primitive long stream |
| `.toList()` | Terminal | `List<T>` | Collects results into a list |
| `.count()` | Terminal | `long` | Counts elements |
| `.reduce(...)` | Terminal | Aggregated value | Folds data using a combining operation |
| `.collect(...)` | Terminal | Depends on collector | Groups, builds map/set/list, computes statistics |
| `.findFirst()` | Terminal | `Optional<T>` | Gets first element by encounter order if present |
| `.anyMatch(p)` | Terminal | `boolean` | Whether any element matches condition |
| `.forEach(action)` | Terminal | `void` | Executes action for elements |

### 2.2. Intermediate operations are optional

~~~java
long count = List.of("A", "B", "C")
    .stream()
    .count(); // 3
~~~

Here the source goes directly to the terminal operation. That is valid. However, a `Stream` cannot be reused **after a terminal operation**:

~~~java
Stream<String> source = List.of("A", "B").stream();
long count = source.count(); // 2
// source.toList(); // Wrong: the Stream has already been operated upon.
~~~

If two computations are needed, create **two new Streams from the `List`**, or combine both statistics in an appropriate collector. Never think of a Stream as a `List` that can be iterated over indefinitely.

### 2.3. Intermediate operations are descriptions, not data copies

~~~java
Stream<String> filtered = List.of("A", "BB", "CCC")
    .stream()
    .filter(s -> s.length() > 1);
~~~

The snippet above creates a pipeline with no terminal operation. `filtered` does not hold a filtered `List` by itself. When calling:

~~~java
List<String> result = filtered.toList();
// ["BB", "CCC"]
~~~

the pipeline is then consumed to collect the required results.

## 3. Common Data Sources

### 3.1. `Collection.stream()` and `parallelStream()`

~~~java
List<String> names = List.of("An", "Bình", "Chi");
Stream<String> sequential = names.stream();

Set<Integer> ids = Set.of(10, 20, 30);
Stream<Integer> idStream = ids.stream();
~~~

A `List` generally has an **encounter order** following element order; `HashSet` does not guarantee a meaningful encounter order such as insertion order. `Set.of(...)` likewise does not provide a fixed iteration order that can be relied on to determine the "first" record.

`parallelStream()` creates a pipeline configured for parallel execution; it **does not automatically make operations more accurate**, does not guarantee better performance, and does not relax the requirement for stateless/non-interfering lambdas.

### 3.2. Arrays and `Arrays.stream`

~~~java
String[] regions = {"NORTH", "SOUTH", "EAST"};
List<String> selected = Arrays.stream(regions)
    .filter(s -> s.length() > 4)
    .toList(); // [NORTH, SOUTH]

int[] quantities = {3, 5, 2};
int sum = Arrays.stream(quantities).sum(); // 10
~~~

Note: `Arrays.stream(int[])` creates an `IntStream`, which **differs** from `Stream<int[]>` containing **a single element that is the entire array** when using `Stream.of(intArray)`. Check the actual stream type before applying `map`, `count`, or `sum`.

### 3.3. `Stream.of`, `empty`, and `ofNullable`

~~~java
List<String> words = Stream.of("decode", "filter", "join")
    .toList();

long emptyCount = Stream.<String>empty().count(); // 0

String optionalTag = null;
long tagCount = Stream.ofNullable(optionalTag).count(); // 0
~~~

`Stream.ofNullable(x)` creates 0 elements if `x == null`, or 1 element if non-null. It is useful when an optional field may be **absent**, though it does not mean all null data inside a pipeline disappears automatically.

### 3.4. `IntStream`, `LongStream`, and number sequences

~~~java
List<Integer> indexes = IntStream.range(0, 5)
    .boxed()
    .toList(); // [0, 1, 2, 3, 4]

long sum = LongStream.rangeClosed(1, 4)
    .sum(); // 10
~~~

Distinguish:

- `range(0,5)`: contains 0,1,2,3,4, **excluding 5**.
- `rangeClosed(0,5)`: contains 0,1,2,3,4,5.
- `.boxed()`: converts a primitive stream into `Stream<Integer>` or `Stream<Long>` to use object APIs/collectors as needed.

Primitive streams reduce boxing on numeric aggregation paths. However, default `sum()` on `IntStream`/`LongStream` does not report overflow in the manner of `Math.addExact`; for monetary amounts or counters where overflow is unacceptable, use checked addition and an explicit data policy.

### 3.5. On-demand generated sources

~~~java
List<Integer> powersOfTwo = Stream.iterate(
        1, n -> n * 2)
    .limit(5)
    .toList(); // [1, 2, 4, 8, 16]

List<String> markers = Stream.generate(() -> "PENDING")
    .limit(3)
    .toList(); // [PENDING, PENDING, PENDING]
~~~

`Stream.iterate` and `Stream.generate` can produce **unbounded** streams. If you run a terminal operation that requires processing all elements—such as `toList()` or `count()`—on an infinite stream without a proper limit/termination condition, the pipeline may **never finish** or run out of memory.

`Stream.iterate(seed,hasNext,next)` (Java 9+) lets you specify a stopping condition directly at the source. `Stream.generate` suits supplier-driven value emission, but requires care with randomness, mutable counters, and parallel execution.

### 3.6. I/O sources: `Files.lines`

~~~java
Path path = Path.of("data/orders.csv");
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long nonEmpty = lines
        .filter(line -> !line.isBlank())
        .count();
    System.out.println(nonEmpty);
}
~~~

The snippet requires importing `java.nio.file.*`, `java.nio.charset.StandardCharsets`, and `java.util.stream.Stream`; `Files.lines` can throw `IOException`.

**Important:** A file-backed Stream owns an I/O resource that must be **closed via try-with-resources**. Calling a terminal operation does not automatically close a file stream. Also, file data may be malformed or modified while being read; guaranteeing batch results requires an input snapshot/manifest contract and an error policy.

### 3.7. Do not turn a source into a Stream and assume a snapshot is locked

A mutable `List` can change between creating the Stream and the terminal traversing it. The Stream API does not automatically capture a consistent snapshot of the source.

In a pipeline requiring repeatable results, you can:

- Use `List.copyOf(input)` after ensuring data is valid and the elements themselves can no longer be mutated.
- Use immutable `record`s or DTOs that disallow state mutation during traversal.
- For very large datasets, use source snapshots/versions and appropriate read strategies instead of copying everything into RAM.

**Never modify an `ArrayList` while a stream is traversing it** and expect deterministic results. Some collections may throw `ConcurrentModificationException`, yet the absence of an exception **does not mean the result is correct**.

## 4. Laziness: when is a pipeline triggered?

Consider:

~~~java
List<String> source = List.of("a", "bb", "ccc");

Stream<Integer> sizes = source.stream()
    .filter(s -> s.length() >= 2)
    .map(String::length);

// Up to here there is no terminal: no output List<Integer> exists yet.
List<Integer> result = sizes.toList(); // [2, 3]
~~~

The two intermediate steps describe the work, while `.toList()` demands the data be produced.

### 4.1. One element often flows through multiple steps

For a sequential pipeline:

~~~text
Source:  ["a", "bb", "ccc"]
         │
filter length >= 2
         ├─ "a"   → dropped
         ├─ "bb"  → map(length)=2
         └─ "ccc" → map(length)=3
         │
toList → [2,3]
~~~

It is not necessarily "filter the entire list, then map the entire list." Many pipelines execute such that each element **passes through operations** on terminal demand, avoiding intermediate structures. However, stateful operations like `sorted` may need to **buffer elements** and alter the traversal strategy.

### 4.2. Short-circuit: a terminal may stop early

~~~java
Optional<String> firstLong = Stream.of(
        "a", "bb", "ccc", "dddd")
    .filter(s -> s.length() >= 3)
    .findFirst();

System.out.println(firstLong.orElse("NONE")); // ccc
~~~

With an **ordered sequential** source, after seeing `"ccc"`, `findFirst` does not need to traverse later elements to satisfy the result. Similarly, `anyMatch` can stop upon finding one matching element, and `allMatch` stops upon finding a counterexample.

### 4.3. `count()` may be optimized to skip `map`/`peek`

Do not use side effects inside intermediate operations to infer they are guaranteed to run:

~~~java
long count = List.of(1, 2, 3).stream()
    .peek(n -> System.out.println("saw " + n))
    .count(); // 3
~~~

For a known-size source and operations that do not change element count, Java may compute `count()` **without traversing each element**, so `"saw ..."` is **not guaranteed to appear**.

`peek` is useful for controlled debugging; never place mandatory business logic or accuracy-critical counting inside `peek`, because lazy execution, short-circuiting, and implementation optimizations can bypass those calls.

### 4.4. Having a terminal does not mean traversing the entire source

| Terminal | Can stop early? | Notes |
| --- | --- | --- |
| `findFirst()` | Yes | Once the first element in encounter order is found |
| `findAny()` | Yes | May pick any element, especially in parallel |
| `anyMatch()` | Yes | When an element matches |
| `allMatch()` | Yes | When an element fails to match |
| `noneMatch()` | Yes | When an element matches |
| `limit(n).toList()` | Yes for many sources/cases | Needs at most n elements after preceding steps |
| `count()` | Can be optimized | Does not always call every lambda |
| `sorted().toList()` | Usually needs to inspect all finite data | Stateful global ordering |
| `collect(groupingBy(...))` | Usually traverses all input | Building groups requires full data |

Because of short-circuiting, operations **with side effects** in lambdas must not be treated as guaranteed write paths.

## 5. Stateless intermediate operations: `filter`, `map`, and `mapToLong`

### 5.1. `filter` selects elements, it does not transform them

~~~java
List<Integer> positive = Stream.of(-3, 0, 5, 8)
    .filter(n -> n > 0)
    .toList(); // [5, 8]
~~~

`filter(Predicate<T>)` takes a `boolean`-returning condition and retains matching elements. A non-matching record will **not reach** subsequent intermediate/terminal operations, yet dropping that record from the result is not equivalent to **recording a rejection reason into quarantine**.

### 5.2. `map` transforms one element into one element

~~~java
List<String> uppercase = Stream.of("north", "south")
    .map(String::toUpperCase)
    .toList(); // [NORTH, SOUTH]
~~~

`map(Function<T,R>)` changes the traversed element type from `T` to `R`. For business data, one typically maps a validated **RawEvent** to a **NormalizedEvent**, or an event to a grouping key.

~~~java
record Line(String sku, long amountVnd) {}

List<Line> normalized = Stream.of(
        new Line(" PEN ", 100L),
        new Line("BOOK", 200L))
    .map(line -> new Line(
        line.sku().trim(), line.amountVnd()))
    .toList();
~~~

The example creates a **new record** without mutating the source object. Pure transformations make pipelines repeatable, testable, and parallelizable.

### 5.3. Choosing primitive streams for numeric values

~~~java
long total = Stream.of(10L, 20L, 30L)
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact); // 60
~~~

Primitive streams (`IntStream`, `LongStream`, `DoubleStream`) support `sum`, `average`, `min`, `max`, `summaryStatistics`, and `reduce` without boxing each element during arithmetic steps.

For integer monetary amounts, this lesson uses `long` and `Math.addExact` to **detect overflow**. That is an illustrative choice for currency units without decimals. With multiple currencies and decimal precision, use `BigDecimal` with an appropriate scale and rounding policy; never use `double` just because `DoubleStream` looks convenient.

### 5.4. Pipelines can chain multiple intermediate operations

~~~java
List<Long> amounts = Stream.of(-10L, 0L, 25L, 40L)
    .filter(n -> n > 0L)
    .map(n -> n * 2L)
    .toList(); // [50, 80]
~~~

When a transform can overflow (e.g., doubling an amount), use `Math.multiplyExact(n, 2L)` instead of `n * 2L` if wraparound is unacceptable to business logic.

### 5.5. `map` is not `peek`

If you want to construct a new DTO, use:

~~~java
Stream<String> codes = orders.stream()
    .map(Order::sku);
~~~

Do not use:

~~~java
orders.stream()
    .peek(order -> order.setSku(order.getSku().trim()))
    .toList();
~~~

`peek` is not intended for mutating business state, and mutable DTOs can be shared across workers. Prefer immutable records or explicit normalization steps.

## 6. `map` vs `flatMap`: one element or many elements?

Suppose each order contains multiple lines:

~~~java
record OrderLines(String orderId, List<String> skus) {}

List<OrderLines> orders = List.of(
    new OrderLines("O1", List.of("PEN", "BOOK")),
    new OrderLines("O2", List.of("BOOK"))
);
~~~

Using `map(OrderLines::skus)`:

~~~java
List<List<String>> nested = orders.stream()
    .map(OrderLines::skus)
    .toList();
// [[PEN, BOOK], [BOOK]]
~~~

Each order produces **one list**, so the result remains nested.

To traverse each SKU individually:

~~~java
List<String> allSkus = orders.stream()
    .flatMap(order -> order.skus().stream())
    .toList();
// [PEN, BOOK, BOOK]
~~~

`flatMap` turns each input element into **a Stream of 0..n elements**, then flattens those substreams into a single result stream.

### 6.1. When to use `flatMap` in DATA_PROCESSING?

- An order contains multiple product lines.
- A JSON record contains a nested array that must yield multiple normalized records.
- A batch group contains multiple chunks.
- A join result can produce multiple valid pairs.
- A record expands into **0, 1, or more** output kinds per contract.

**Note:** `flatMap` does not automatically guarantee keyed joins or prevent data multiplication. If a relationship is many-to-many, output counts can surge dramatically; verify business cardinality and resource limits.

### 6.2. Combining `flatMap`, `distinct`, `sorted`

~~~java
List<String> uniqueSkus = orders.stream()
    .flatMap(order -> order.skus().stream())
    .distinct()
    .sorted()
    .toList(); // [BOOK, PEN]
~~~

The three steps serve three distinct roles:

1. `flatMap`: produces individual SKU elements.
2. `distinct`: removes duplicate SKUs.
3. `sorted`: determines output order.

Do not use `distinct` on business records simply because "two records look alike"; you must define **business identity**, such as `eventId` or `(source,eventId)`. `distinct` uses `equals`, and does not understand business-defined dedup keys.

### 6.3. `mapMulti` is another option in Java 17

`mapMulti` (Java 16+) also allows one element to emit multiple elements without creating a substream per input:

~~~java
List<String> flattened = orders.stream()
    .<String>mapMulti((order, out) -> {
        for (String sku : order.skus()) {
            out.accept(sku);
        }
    })
    .toList(); // [PEN, BOOK, BOOK]
~~~

`mapMulti` is helpful when one element generates a small number (0..n) of elements, but **there is no need to replace `flatMap` everywhere**. First choose what is clearest and conforms to the contract; optimize allocation only when profiling shows value.

## 7. Stateful intermediate operations: `distinct`, `sorted`, `limit`, `skip`

Not all intermediate operations have the same cost. Some can decide output while inspecting one element at a time; others must remember previous elements or the entire input.

| Operation | Role | Requires state? | Notes |
| --- | --- | --- | --- |
| `filter` | Selects by predicate | Usually no | Predicate must not depend on mutable counters |
| `map` | Transforms T → R | Usually no | Transform should be pure/non-interfering |
| `flatMap` | 1 → 0..n | Per substream | Can increase cardinality |
| `distinct` | Removes duplicates via `equals` | Yes, per seen value | Can consume large RAM |
| `sorted` | Orders elements | Usually needs full-data buffer | Unbounded streams may never finish |
| `limit(n)` | Takes at most first n | Short-circuits when possible | Encounter order affects chosen elements |
| `skip(n)` | Skips first n elements | By position | Can be costly with parallel ordered streams |
| `takeWhile(p)` | Takes contiguous matching prefix | Depends on order/prefix | Not the same as `filter` |
| `dropWhile(p)` | Drops contiguous matching prefix | Depends on order/prefix | Does not drop later matching elements |

### 7.1. `distinct()` uses `equals/hashCode`

~~~java
record Tag(String value) {}

List<Tag> tags = Stream.of(
        new Tag("core"),
        new Tag("mobile"),
        new Tag("core"))
    .distinct()
    .toList();
// [Tag[value=core], Tag[value=mobile]]
~~~

A `record` provides value-based `equals`/`hashCode` over its components. With custom mutable classes, if `equals/hashCode` are unstable or reference fields mutated during traversal, `distinct` behaves unpredictably.

In an **ordered** stream, `distinct` retains the first representative in encounter order. With **unordered/parallel** streams, do not assume which representative is kept if distinct objects compare `equals`.

### 7.2. `sorted()` with an explicit comparator

~~~java
record Scored(String id, long amountVnd) {}

List<String> orderedIds = Stream.of(
        new Scored("B", 50),
        new Scored("C", 100),
        new Scored("A", 100))
    .sorted(
        Comparator.comparingLong(Scored::amountVnd)
            .reversed()
            .thenComparing(Scored::id))
    .map(Scored::id)
    .toList();
// [A, C, B]
~~~

When records share the same amount, `thenComparing(id)` creates a **deterministic tie-breaker**, avoiding dependence on arbitrary source order.

**Comparator notes:** a comparator must be consistent, properly ordered, and must not read external mutable state that changes during comparisons. Sorting large data in RAM costs **O(n log n)** comparisons and typically requires buffering; do not treat `sorted()` as an O(1)-memory streaming operation.

### 7.3. `limit` and `skip` follow encounter order

~~~java
List<Integer> page = IntStream.range(0, 10)
    .boxed()
    .skip(3)
    .limit(4)
    .toList(); // [3, 4, 5, 6]
~~~

This is **pagination over an ordered sequence**. If the source is an unstable `HashSet` or the pipeline is `unordered()`, `skip(3)`/`limit(4)` does not guarantee selecting the same result set across runs.

For large datasets requiring stable pagination, you typically need **a unique sort key, cursor/keyset pagination, or a source snapshot contract**. `skip` on a Stream is not a complete substitute for database/broker pagination.

### 7.4. `takeWhile` and `dropWhile` are not `filter`

~~~java
List<Integer> input = List.of(2, 4, 7, 6, 8);

List<Integer> a = input.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList(); // [2, 4]

List<Integer> b = input.stream()
    .filter(n -> n % 2 == 0)
    .toList(); // [2, 4, 6, 8]

List<Integer> c = input.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList(); // [7, 6, 8]
~~~

With an **ordered stream**, `takeWhile` takes the longest contiguous prefix satisfying the condition; `dropWhile` drops that prefix. With an **unordered stream**, the subset taken/dropped may not correspond to a prefix in any order you expect.

## 8. Terminal operations: when do you need a value, a list, or an action?

A terminal operation **consumes the Stream** and produces an outcome. Choose the terminal according to the business question rather than defaulting every pipeline to `.collect(toList())`.

### 8.1. Data retrieval group

~~~java
List<String> values = Stream.of("A", "B", "C")
    .toList();

Optional<String> first = Stream.of("A", "B")
    .findFirst();

long length = Stream.of("A", "B").count();
~~~

Results:

- `values = [A,B,C]`;
- `first = Optional[A]`;
- `length = 2`.

`findFirst()` returns `Optional<T>` because the Stream may be empty. Do not call `.get()` unchecked; use `orElse`, `orElseThrow`, `ifPresent`, or handle the absent case.

### 8.2. Condition matching group

~~~java
boolean anyOver100 = Stream.of(20, 50, 150)
    .anyMatch(n -> n > 100); // true

boolean allPositive = Stream.of(20, 50, 150)
    .allMatch(n -> n > 0); // true

boolean noneNegative = Stream.of(20, 50, 150)
    .noneMatch(n -> n < 0); // true
~~~

For an **empty** Stream:

- `anyMatch(...)` returns `false`;
- `allMatch(...)` returns `true`;
- `noneMatch(...)` returns `true`.

This follows quantifier logic; if the business requirement is "there must be at least one record, and all must be valid," you must **check non-emptiness separately**, rather than relying solely on `allMatch`.

### 8.3. `min` and `max`

~~~java
Optional<Integer> max = Stream.of(7, 3, 9, 5)
    .max(Integer::compareTo); // Optional[9]

long maxAmount = LongStream.of(10L, 40L, 20L)
    .max()
    .orElseThrow(); // 40
~~~

`max()` and `min()` can return empty; the terminal does not guarantee the input has data. For reports requiring input, `orElseThrow()` may fit; for reports permitting empty input, declare the `null`/`0`/`NO_DATA` rule explicitly.

### 8.4. `forEach` is terminal, with limitations

~~~java
Stream.of("A", "B", "C")
    .forEach(System.out::println);
~~~

`forEach` fits controlled observation or output writing, but **does not guarantee order** on a parallel stream. When encounter order must be preserved during emission, `forEachOrdered` exists, at potential synchronization cost.

**Avoid using `forEach` to mutate a shared `HashMap`** to implement manual grouping/reducing; collectors/primitive reductions have clearer semantics and are usually safer.

### 8.5. `Stream.toList()` and `Collectors.toList()` are not identical

Since Java 16, `Stream.toList()` returns a **structurally unmodifiable list**:

~~~java
List<Integer> list = Stream.of(1, 2, 3).toList();
// list.add(4); // UnsupportedOperationException
~~~

Meanwhile, `Collectors.toList()` makes **no guarantees** about the implementation type, mutability, serializability, or thread safety of the returned list:

~~~java
List<Integer> result = Stream.of(1, 2, 3)
    .collect(Collectors.toList());
~~~

If you genuinely need a mutable `ArrayList`, request it explicitly:

~~~java
ArrayList<Integer> mutable = Stream.of(1, 2, 3)
    .collect(Collectors.toCollection(ArrayList::new));
mutable.add(4);
~~~

Do not infer list mutability from the method name; choose the collector based on the output data contract.

## 9. `reduce`: folding data and associativity conditions

An important terminal of the Stream API is `reduce`, used to combine multiple elements via a combining operation.

### 9.1. Reduce with identity

~~~java
long sum = LongStream.of(10L, 20L, 30L)
    .reduce(0L, Math::addExact); // 60
~~~

In the example:

- **Identity `0L`** is the neutral element for addition.
- **Accumulator `Math::addExact`** adds elements and checks for overflow.
- The terminal produces **a single value**.

An operation eligible for parallel reduction requires a valid identity and an **associative** combining function. Mathematical integer addition is associative; `Math.addExact` throws when exceeding `long` bounds, so detecting overflow is an intentional part of the contract.

### 9.2. Example of incorrect reduce because subtraction is not associative

~~~java
int sequential = Stream.of(10, 3, 2)
    .reduce(0, (a, b) -> a - b); // -15
~~~

Subtraction is not associative: `(10 - 3) - 2` differs from `10 - (3 - 2)`. Therefore `reduce` with subtraction in a parallel stream can yield different results depending on grouping; never use it for a total needing stable repeatability.

### 9.3. A wrong identity also gives a wrong result

~~~java
long wrong = LongStream.of(10L, 20L)
    .reduce(1L, Long::sum); // 31, not 30
~~~

`1L` is not the identity for addition. In parallel reduction, the identity may be applied across **multiple branches**, amplifying the error. Verify using:

\[
op(identity,x)=x,\qquad op(x,identity)=x
\]

and associativity of the combining operation.

### 9.4. Avoid mutable accumulators in `reduce`

Broken by design:

~~~java
List<String> result = words.parallelStream()
    .reduce(
        new ArrayList<String>(),
        (list, word) -> {
            list.add(word);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        });
~~~

`reduce` is not meant for passing a **shared mutable identity** into multiple branches. Use `collect` with a supplier creating separate containers and a proper combiner, or `toList` if the output is just a list.

### 9.5. `BigDecimal` for decimal values

If business logic uses monetary amounts with fractional digits:

~~~java
BigDecimal total = Stream.of(
        new BigDecimal("10.25"),
        new BigDecimal("20.10"))
    .reduce(BigDecimal.ZERO, BigDecimal::add);
// 30.35
~~~

When multiplying/dividing, choose precision/scale and rounding policy. Do not replace all monetary math with `double` and expect totals to compare reliably with `==`.

## 10. `collect`: turning a Stream into an aggregate structure

`collect` is a very useful terminal for creating **`Map`, `List`, `Set`, groups, and summary tables**.

### 10.1. Creating sets and preserving order when needed

~~~java
Set<String> uniqueTags = Stream.of(
        "core", "mobile", "core")
    .collect(Collectors.toSet());
~~~

`Collectors.toSet()` makes no guarantees on concrete set type or iteration order. If deterministic display output is needed:

~~~java
Set<String> sortedTags = Stream.of(
        "core", "mobile", "core")
    .collect(Collectors.toCollection(TreeSet::new));
// [core, mobile] when printed from TreeSet
~~~

### 10.2. `groupingBy`: grouping by key

~~~java
record Sale(String region, long amount) {}

List<Sale> sales = List.of(
    new Sale("NORTH", 30L),
    new Sale("SOUTH", 20L),
    new Sale("NORTH", 10L)
);

Map<String, Long> byRegion = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.reducing(
            0L, Sale::amount, Math::addExact)));
// {NORTH=40, SOUTH=20}
~~~

Here:

1. `Sale::region` is the **classifier**.
2. `TreeMap::new` is the **map factory** creating results with deterministic key order.
3. `reducing(0L,Sale::amount,Math::addExact)` is the **downstream collector** summing per group.

If overflow checks are not required by contract, `Collectors.summingLong(Sale::amount)` is simpler; however, it carries `long` overflow risk like ordinary addition.

### 10.3. `groupingBy` for counting

~~~java
Map<String, Long> countByRegion = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::region,
        TreeMap::new,
        Collectors.counting()));
// {NORTH=2, SOUTH=1}
~~~

**Counting** and **summing amounts** are two distinct questions. Do not take a total amount and treat it as a record count, and do not take record count as throughput if one record can contain multiple child transactions.

### 10.4. `partitioningBy`: splitting into two boolean groups

~~~java
Map<Boolean, List<Integer>> byValidity =
    Stream.of(-2, 0, 3, 5)
        .collect(Collectors.partitioningBy(n -> n > 0));

// false -> [-2, 0]
// true  -> [3, 5]
~~~

When business classification has more than two states (`ACCEPTED`, `REJECTED`, `INVALID`, `DUPLICATE`), a single-predicate `partitioningBy` is insufficient; use a **classification enum**, `groupingBy`, or separate pipelines with branch-count reconciliation.

### 10.5. `toMap`: handling duplicate keys intentionally

~~~java
record Item(String sku, long amount) {}

Map<String, Long> amounts = Stream.of(
        new Item("PEN", 20L),
        new Item("BOOK", 30L),
        new Item("PEN", 10L))
    .collect(Collectors.toMap(
        Item::sku,
        Item::amount,
        Math::addExact,
        TreeMap::new));
// {BOOK=30, PEN=30}
~~~

If you call `toMap(keyMapper,valueMapper)` **without a merge function** and encounter duplicate keys, Java throws `IllegalStateException`. That can be **desirable** when keys must be unique; do not blindly merge/overwrite just to make code keep running.

When merging is appropriate, the merge function must express the business rule: summing amounts, picking the latest by version, or failing closed on conflict. Do not use `(oldValue,newValue) -> newValue` unless "last write wins" is justified.

### 10.6. `joining` and statistics

~~~java
String labels = Stream.of("normalize", "filter", "join")
    .collect(Collectors.joining(" > "));
// normalize > filter > join

LongSummaryStatistics stats = LongStream.of(
        10L, 20L, 30L)
    .summaryStatistics();
// count=3, sum=60, min=10, average=20.0, max=30
~~~

`LongSummaryStatistics` is convenient for batch observation, though `sum` must still be evaluated against `long` bounds. For multi-group data or p95/p99 percentiles, `summaryStatistics` **does not produce histograms/quantiles**; another appropriate structure or library is needed.

### 10.7. `collect` does not mean output is always small

If a Stream contains 100 million events and you call `.toList()`, the program may have to keep **100 million references** plus their corresponding objects in RAM.

Similarly:

- `groupingBy(eventId)` can create one group per event—extremely high cardinality.
- `distinct` can require a very large seen-values set.
- `sorted` often must buffer many elements.

For large datasets, you need partitioning, bounded batches, external sorting, state stores, or streaming/distributed mechanisms as required. **The Stream API does not automatically spill to disk or backpressure an unbounded source just because it is written as a pipeline.**

## 11. Full Problem: order events and output contract

To make source, intermediate, and terminal operations concrete, we will write a runnable **Java 17** example. The input consists of eight raw events:

| ID | Region | Amount VND | Status | Tags | Branch |
| --- | --- | ---: | --- | --- | --- |
| E01 | NORTH | 120 | ACCEPT | core, retail | ACCEPTED |
| E02 | SOUTH | 80 | ACCEPT | mobile | ACCEPTED |
| E03 | NORTH | 100 | REJECT | review | REJECTED |
| E04 | SOUTH | 50 | ACCEPT | core, mobile | ACCEPTED |
| E05 | NORTH | 30 | ACCEPT | core | ACCEPTED |
| E06 | EAST | 0 | ACCEPT | test | INVALID (non-positive amount) |
| E07 | EAST | 200 | ACCEPT | mobile | ACCEPTED |
| E08 | SOUTH | 20 | ACCEPT | retail, core | ACCEPTED |

### 11.1. Processing rules

1. An event is valid when ID and region are non-blank, `status` is `ACCEPT/REJECT`, `amountVnd > 0`, and `tags` is a valid list.
2. Valid events with `status=ACCEPT` contribute to report totals; valid events with `status=REJECT` go to the rejected branch.
3. Events failing validation go to the `INVALID` branch. Production requires an error/quarantine policy; the example simply counts them for illustration.
4. The source is frozen as **an immutable `List`**, with distinct IDs in this dataset; dedup/replay are not simulated in the core example.
5. Amounts use **integer VND in `long`**; summation uses `Math.addExact`.
6. Top 3 is chosen by **descending amount, ascending ID** for deterministic tie-breaking.
7. Report results must fully reconcile **input counts, regional totals, grand total, and tag set**.

### 11.2. Hand-computed oracle

\[
8_{\mathrm{received}} =
6_{\mathrm{accepted}}+
1_{\mathrm{rejected}}+
1_{\mathrm{invalid}}
\]

\[
NORTH=120+30=150
\]

\[
SOUTH=80+50+20=150
\]

\[
EAST=200
\]

\[
GrandTotal=150+150+200=500\;\mathrm{VND}
\]

Top 3: **E07:200**, **E01:120**, **E02:80**. Tags in the ACCEPTED branch after `flatMap → distinct → sorted`: **`[core, mobile, retail]`**.

This is the **example's oracle**: the Java Stream steps must yield the exact same results. If changing worker count, adding `.parallel()`, or changing collectors alters business results, investigate before optimizing performance.

## 12. Java 17: a complete program from source to terminal

Save the following as **`StreamPipelineDemo.java`**. The program uses only the Java 17 standard library, `Collections`, and the `Stream API`.

### 12.1. Source code

~~~java
import java.util.*;
import java.util.stream.*;

public class StreamPipelineDemo {
    enum Outcome {
        ACCEPTED, REJECTED, INVALID
    }

    record RawEvent(
        String id,
        String region,
        long amountVnd,
        String status,
        List<String> tags
    ) {
        RawEvent {
            // Defend against a mutable List passed into the record.
            tags = List.copyOf(tags);
        }
    }

    static boolean valid(RawEvent e) {
        if (e == null) return false;
        if (e.id() == null || e.id().isBlank()) {
            return false;
        }
        if (e.region() == null
                || e.region().isBlank()) {
            return false;
        }
        if (e.amountVnd() <= 0L) {
            return false;
        }
        return "ACCEPT".equals(e.status())
            || "REJECT".equals(e.status());
    }

    static Outcome classify(RawEvent e) {
        if (!valid(e)) return Outcome.INVALID;
        return "ACCEPT".equals(e.status())
            ? Outcome.ACCEPTED
            : Outcome.REJECTED;
    }

    static void require(
        boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    public static void main(String[] args) {
        // SOURCE: immutable collection with encounter order.
        List<RawEvent> input = List.of(
            new RawEvent(
                "E01", "NORTH", 120L, "ACCEPT",
                List.of("core", "retail")),
            new RawEvent(
                "E02", "SOUTH", 80L, "ACCEPT",
                List.of("mobile")),
            new RawEvent(
                "E03", "NORTH", 100L, "REJECT",
                List.of("review")),
            new RawEvent(
                "E04", "SOUTH", 50L, "ACCEPT",
                List.of("core", "mobile")),
            new RawEvent(
                "E05", "NORTH", 30L, "ACCEPT",
                List.of("core")),
            new RawEvent(
                "E06", "EAST", 0L, "ACCEPT",
                List.of("test")),
            new RawEvent(
                "E07", "EAST", 200L, "ACCEPT",
                List.of("mobile")),
            new RawEvent(
                "E08", "SOUTH", 20L, "ACCEPT",
                List.of("retail", "core"))
        );

        // SOURCE -> INTERMEDIATE map(classify)
        // -> TERMINAL collect(groupingBy + counting).
        Map<Outcome, Long> outcomeCounts = input.stream()
            .collect(Collectors.groupingBy(
                StreamPipelineDemo::classify,
                () -> new EnumMap<>(Outcome.class),
                Collectors.counting()));

        // Create a NEW pipeline for another terminal:
        // do not reuse an already-consumed Stream.
        List<RawEvent> accepted = input.stream()
            .filter(StreamPipelineDemo::valid)
            .filter(e -> "ACCEPT".equals(e.status()))
            .toList();

        // TERMINAL reduce with overflow checking.
        long grandTotal = accepted.stream()
            .mapToLong(RawEvent::amountVnd)
            .reduce(0L, Math::addExact);

        // TERMINAL groupingBy + downstream reducing.
        Map<String, Long> amountByRegion =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    RawEvent::region,
                    TreeMap::new,
                    Collectors.reducing(
                        0L, RawEvent::amountVnd,
                        Math::addExact)));

        // Count accepted records in each region.
        Map<String, Long> countByRegion =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    RawEvent::region,
                    TreeMap::new,
                    Collectors.counting()));

        // flatMap: one event has multiple tags;
        // distinct and sorted normalize the tag set.
        List<String> uniqueTags = accepted.stream()
            .flatMap(e -> e.tags().stream())
            .distinct()
            .sorted()
            .toList();

        // Rank by amount DESC, tie-break ID ASC.
        List<String> top3 = accepted.stream()
            .sorted(
                Comparator.comparingLong(
                        RawEvent::amountVnd)
                    .reversed()
                    .thenComparing(RawEvent::id))
            .limit(3)
            .map(e -> e.id() + ":" + e.amountVnd())
            .toList();

        // findFirst and anyMatch: terminals that can
        // short-circuit on ordered sources.
        String firstAcceptedId = input.stream()
            .filter(StreamPipelineDemo::valid)
            .filter(e -> "ACCEPT".equals(e.status()))
            .map(RawEvent::id)
            .findFirst()
            .orElse("NONE");

        boolean hasLargeAccepted = accepted.stream()
            .anyMatch(e -> e.amountVnd() >= 150L);

        long received = input.size();
        long acceptedCount = outcomeCounts.getOrDefault(
            Outcome.ACCEPTED, 0L);
        long rejectedCount = outcomeCounts.getOrDefault(
            Outcome.REJECTED, 0L);
        long invalidCount = outcomeCounts.getOrDefault(
            Outcome.INVALID, 0L);

        long classified = outcomeCounts.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
        long sumByRegions = amountByRegion.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);

        // RECONCILIATION: do not test only one grandTotal.
        require(received == 8L
            && classified == received
            && acceptedCount == 6L
            && rejectedCount == 1L
            && invalidCount == 1L
            && acceptedCount == accepted.size(),
            "CLASSIFICATION_RECONCILIATION_FAILED");

        require(amountByRegion.equals(
            Map.of("NORTH", 150L, "SOUTH", 150L,
                   "EAST", 200L))
            && countByRegion.equals(
                Map.of("NORTH", 2L, "SOUTH", 3L,
                       "EAST", 1L))
            && sumByRegions == grandTotal
            && grandTotal == 500L,
            "AMOUNT_RECONCILIATION_FAILED");

        require(top3.equals(
            List.of("E07:200", "E01:120", "E02:80"))
            && uniqueTags.equals(
                List.of("core", "mobile", "retail"))
            && "E01".equals(firstAcceptedId)
            && hasLargeAccepted,
            "SELECTION_RECONCILIATION_FAILED");

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d"
                + " rejected=%d invalid=%d%n",
            received, acceptedCount,
            rejectedCount, invalidCount);
        System.out.println(
            "amountByRegion=" + amountByRegion);
        System.out.println(
            "countByRegion=" + countByRegion);
        System.out.println("grandTotal=" + grandTotal);
        System.out.println("uniqueTags=" + uniqueTags);
        System.out.println("top3=" + top3);
        System.out.println(
            "firstAcceptedId=" + firstAcceptedId);
        System.out.println(
            "hasLargeAccepted=" + hasLargeAccepted);
        System.out.println("reconciliation=PASS");
    }
}
~~~

### 12.2. Compile and run

~~~bash
javac StreamPipelineDemo.java
java StreamPipelineDemo
~~~

Expected output:

~~~text
received=8 accepted=6 rejected=1 invalid=1
amountByRegion={EAST=200, NORTH=150, SOUTH=150}
countByRegion={EAST=1, NORTH=2, SOUTH=3}
grandTotal=500
uniqueTags=[core, mobile, retail]
top3=[E07:200, E01:120, E02:80]
firstAcceptedId=E01
hasLargeAccepted=true
reconciliation=PASS
~~~

### 12.3. Why does the example create multiple new Streams?

`input` and `accepted` are **Lists**: calling `.stream()` multiple times is valid when the source is stable. Conversely, **a single `Stream` object cannot be reused**:

~~~java
// Correct: two new pipelines from one List.
long positives = input.stream()
    .filter(StreamPipelineDemo::valid)
    .count();

long totalRows = input.stream().count();
~~~

`input` in this snippet is the list from the program above. `.filter(...).count()` applies the validity condition; `totalRows` counts every received record, including invalid ones.

Here `positives=7` (all valid records: 6 ACCEPT and 1 REJECT), while `totalRows=8`. Mixing up the two populations causes quality ratios or throughput to be misreported.

### 12.4. Why `Math.addExact`?

Default `long` addition can overflow if the sum exceeds the numeric range. For monetary reports, **detecting and stopping on overflow** is safer than silently returning a negative or wrong number.

~~~java
long dangerous = Long.MAX_VALUE;
// long wrong = dangerous + 1L; // Wraparound.
// long safe = Math.addExact(dangerous, 1L);
// Math.addExact throws ArithmeticException.
~~~

`Math.addExact` does not solve every monetary concern: source, VND unit, refunds/negative amounts, exchange rates, rounding, and rule versions still need a contract. In the demo, non-positive values are marked INVALID to keep the focus on Stream structure; real systems may have valid refunds requiring **a separate business branch**.

### 12.5. Why `EnumMap` and `TreeMap`?

`EnumMap<Outcome, Long>` fits when keys are a finite enum. `TreeMap<String,Long>` prints `amountByRegion` in sorted region-name order, making expected output **deterministically repeatable**.

If using `HashMap`, do not rely on display order of `toString()` or `entrySet()`; compare map contents with `equals` and sort only when order is an actual requirement.

## 13. Tracing the sample pipeline element by element

Consider the path producing `accepted`:

~~~mermaid
flowchart LR
    A["List 8 raw events"] --> B["stream()"]
    B --> C["filter(valid): 7"]
    C --> D["filter(ACCEPT): 6"]
    D --> E["toList(): 6 accepted events"]
~~~

### 13.1. Step-by-step table

| Event | After `filter(valid)` | After `filter(ACCEPT)` | Present in `accepted.toList()`? |
| --- | --- | --- | --- |
| E01 | Yes | Yes | Yes |
| E02 | Yes | Yes | Yes |
| E03 | Yes | **No**, status REJECT | No |
| E04 | Yes | Yes | Yes |
| E05 | Yes | Yes | Yes |
| E06 | **No**, amount=0 | Does not reach next step | No |
| E07 | Yes | Yes | Yes |
| E08 | Yes | Yes | Yes |

Distinction to keep clear: **every event absent from `accepted` does not necessarily have the same reason**. E03 was intentionally rejected, while E06 is invalid. That is why the reporting code also uses `classify` and `groupingBy(counting())` to preserve per-branch counts.

### 13.2. Do not use a single `filter` to replace the entire error policy

~~~java
List<RawEvent> accepted = input.stream()
    .filter(StreamPipelineDemo::valid)
    .filter(e -> "ACCEPT".equals(e.status()))
    .toList();
~~~

The snippet above **does not automatically generate a quarantine report or audit entry** for dropped items. If a pipeline must classify and store errors, design the storage and completion criteria explicitly, such as:

- Producing an `Outcome` in an explicit classify step.
- Routing invalid items to an appropriate output stream/quarantine.
- Aggregating `accepted/rejected/invalid/duplicate/pending` per contract.
- Reconciling completely before checkpoint/sink commit.

**The Stream API is an element-processing tool, not a job-completion protocol or a guarantee of delivery to a sink.**

### 13.3. `map` and `flatMap` in their proper places

In the code:

~~~java
List<String> tags = accepted.stream()
    .flatMap(event -> event.tags().stream())
    .distinct()
    .sorted()
    .toList();
~~~

If `flatMap` is replaced with `map`, the result becomes a **Stream of `List<String>`**; `distinct` then compares tag lists rather than **deduplicating individual tags**. That is a data-granularity bug, not a syntax error.

### 13.4. `sorted` then `limit` differs from `limit` then `sorted`

To get the top 3 largest:

~~~java
Comparator<RawEvent> byAmountDescendingThenId =
    Comparator.comparingLong(RawEvent::amountVnd)
        .reversed()
        .thenComparing(RawEvent::id);

accepted.stream()
    .sorted(byAmountDescendingThenId)
    .limit(3)
    .toList();
~~~

Meaning: sort the entire set by rank, then take the first three. Conversely:

~~~java
accepted.stream()
    .limit(3)
    .sorted(byAmountDescendingThenId)
    .toList();
~~~

Meaning: take **the first three events in encounter order** and rank only among those three. E07 with 200 VND arrives later and would be excluded, so the result is not the global top 3.

`byAmountDescendingThenId` in these two snippets is the comparator declared right above; `accepted` and `RawEvent` come from the example in Section 12.

### 13.5. Operation order affects semantics

`filter` should normally be placed before an expensive `map` **when doing so does not alter the condition's meaning**. However, do not reorder arbitrarily if:

- The predicate relies on a normalized field.
- `map` can produce multiple records from one event.
- `limit`/`skip` depend on encounter order.
- `sorted` must evaluate the set after/before filtering per contract.
- A transformation can throw an exception that the error policy requires classifying.

**Pipeline optimization must preserve semantics**, not merely run faster on a small sample.

## 14. Empty streams and missing values

With an empty pipeline:

~~~java
List<Long> empty = List.of();

long count = empty.stream().count(); // 0
long sum = empty.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact); // 0
Optional<Long> first = empty.stream().findFirst();
// Optional.empty
~~~

`reduce(identity,operator)` returns the identity when empty, whereas `min/max/findFirst` typically return an empty `Optional`.

### 14.1. Is empty valid data or a source error?

Two different cases:

- **Confirmed empty input snapshot:** a report with total 0 and status `NO_DATA` can be valid.
- **Source expected to have data but read wrong partition/range:** total 0 signals a **completeness failure** and must not be published as success.

The Stream API knows nothing about manifests or source completeness criteria. Implementers must verify:

\[
ReceivedCount = ExpectedManifestCount
\]

when the source contract permits such reconciliation, alongside checking partitions, source versions, errors, and processing branches.

### 14.2. Handling nulls intentionally

~~~java
List<String> nonNull = Stream.<String>of(
        "A", null, "B")
    .filter(Objects::nonNull)
    .toList(); // [A, B]
~~~

Do not use `List.of("A",null)` because `List.of` rejects null elements; the snippet uses `Stream.of` to illustrate null filtering.

If `null` carries business meaning ("not provided," "corrupted data," "not applicable"), classify per contract instead of always discarding. Also verify `Collectors.toMap` constraints regarding null keys/values when missing data is possible.

## 15. A Stream can be consumed only once

A Stream is not a new collection. A Stream object represents a pipeline with a consumption lifecycle:

~~~text
Stream created → intermediate chained → terminal → consumed
                                           │
                                           └─ Do not reuse
~~~

### 15.1. Wrong: a second terminal on the same Stream

~~~java
Stream<Integer> numbers = Stream.of(2, 4, 6);
long count = numbers.count();

// IllegalStateException is normally thrown here:
// long sum = numbers.mapToInt(Integer::intValue).sum();
~~~

Never design around reusing a Stream after a terminal; some implementations detect it early, and the contract prohibits reuse.

### 15.2. Right: create a new Stream from a re-traversable source

~~~java
List<Integer> numbers = List.of(2, 4, 6);

long count = numbers.stream().count(); // 3
int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 12
~~~

Here `numbers` is an immutable List, allowing multiple pipelines. If the source is `Files.lines` or a **single-read** cursor/network stream, you cannot arbitrarily recreate streams from the same object once passed; you must **reopen the source, buffer within bounds, or gather multiple metrics in one pass**.

### 15.3. Supplier to construct fresh pipelines

If the same filter expression is needed multiple times over a **re-traversable source**:

~~~java
List<Integer> input = List.of(-2, 1, 3, 5);
Supplier<Stream<Integer>> positives = () ->
    input.stream().filter(n -> n > 0);

long count = positives.get().count(); // 3
int sum = positives.get()
    .mapToInt(Integer::intValue)
    .sum(); // 9
~~~

The snippet requires importing `java.util.*`, `java.util.function.Supplier`, and `java.util.stream.Stream`. Here `Supplier` creates a **new Stream** every time; it must not return the **same consumed Stream object**.

If `input` is mutable and modified between calls, the two results may no longer describe the same snapshot. For consistent batch reporting, freeze the input version/snapshot.

### 15.4. `close()` is distinct from a terminal operation

`Stream` has `close()` because certain sources like `Files.lines` must release resources. Calling `.count()` or `.toList()` **does not automatically close** I/O sources. Conversely, calling `close()` does not finish pending deferred processing; it closes the pipeline/resources per Stream mechanics.

## 16. Non-interference and statelessness: two key requirements

Java Streams are designed so functions passed into pipelines **do not interfere with the source** and typically **do not hold per-element mutable state**.

### 16.1. Non-interfering: do not modify the source during traversal

Example to avoid:

~~~java
List<String> input = new ArrayList<>(
    List.of("A", "B", "C"));

// Wrong: mutating the collection being traversed.
// input.stream().forEach(input::remove);
~~~

This can throw `ConcurrentModificationException`, produce wrong results, or depend on implementation. To produce filtered data, **collect into a new List**:

~~~java
List<String> withoutB = input.stream()
    .filter(s -> !s.equals("B"))
    .toList();
// [A, C]
~~~

To remove in-place from a mutable collection, `removeIf` exists with its own contract; do not mix in-place source mutation into a Stream traversing that same source.

### 16.2. Stateless: do not use mutable counter variables outside lambdas

~~~java
int[] counter = {0};

// Avoid using an external counter to pick "every second element".
// List<Integer> broken = input.stream()
//     .filter(x -> counter[0]++ % 2 == 0)
//     .toList();
~~~

Lambdas like this depend on **invocation order and call count**, which become unpredictable under parallel streams or optimizations. An ordered indexed source should be expressed using an explicit index range:

~~~java
List<String> input = List.of("A", "B", "C", "D");
List<String> evenPositions = IntStream.range(
        0, input.size())
    .filter(i -> i % 2 == 0)
    .mapToObj(input::get)
    .toList(); // [A, C]
~~~

For `ArrayList`/`List.of`, `get(i)` is efficient by index. For `LinkedList`, repeated `get(i)` calls can make the program **O(n²)**; choose collections/iterators suited to the workload.

### 16.3. Side effects in `map` can cause distributed/parallel bugs

Avoid:

~~~java
Map<String, Long> totals = new HashMap<>();

// Wrong with parallelStream; and hard to verify even sequentially.
// events.parallelStream()
//     .map(e -> totals.merge(
//         e.region(), e.amountVnd(), Long::sum))
//     .toList();
~~~

`HashMap` is not safe for concurrent updates across threads; side effects in lambdas can also be skipped when terminals short-circuit or optimize. Use **collectors**, isolated accumulators, or keyed state owners with synchronization boundaries.

### 16.4. `peek` is not a commit/audit mechanism

~~~java
Stream<String> stream = Stream.of("A", "B")
    .peek(System.out::println);
~~~

With no terminal operation, nothing should be expected to print. Moreover, even with a terminal, never use `peek` to:

- Record processed source offsets.
- Send emails, write to databases, or update inventory.
- Acknowledge messages to a broker.
- Count mandatory processed events.

Those belong in an **explicit processing stage/terminal/sink protocol** with error handling and commit guarantees, not a debugging callback inside an intermediate operation.

## 17. Encounter order: to what extent is order guaranteed?

**Encounter order** is the element order defined by the source or pipeline. It is not synonymous with thread execution order.

### 17.1. Which sources have order?

| Source | Encounter order |
| --- | --- |
| `List` or `ArrayList` | Element order |
| `LinkedHashSet` | Typically insertion order per collection contract |
| `TreeSet` | Comparator order |
| `HashSet` | No order guaranteed as a contract |
| `IntStream.range(...)` | Increasing numeric order |
| `Stream.generate(...)` | No useful encounter order for business positioning |
| Sequential file lines | Line order of the source |

If a report needs "top 10 latest," do not call `.limit(10)` on a `HashSet` and assume it is top 10. Use reliable timestamps/order keys and handle ties.

### 17.2. `findFirst` and `findAny`

~~~java
List<String> data = List.of("A", "B", "C");

String first = data.stream()
    .findFirst()
    .orElseThrow(); // A
~~~

With an ordered Stream, `findFirst` follows encounter order. `findAny` may return **any** element, which is useful when order is unneeded, especially in parallel:

~~~java
String any = data.parallelStream()
    .findAny()
    .orElseThrow();
// Not guaranteed to always be A.
~~~

Do not use `findAny()` to select the "latest record," "highest version," or "first command for an entity" when business logic requires a specific order.

### 17.3. `forEach` and `forEachOrdered`

~~~java
List<Integer> input = List.of(1, 2, 3, 4);

input.parallelStream().forEach(System.out::println);
// Output line order may vary.

input.parallelStream().forEachOrdered(System.out::println);
// Preserves encounter order when source is ordered.
~~~

`forEachOrdered` **does not turn three remote API calls into a transaction**; it only constrains the terminal action order according to encounter order. If an action fails halfway through, previously executed actions are not rolled back automatically.

### 17.4. `unordered()` should be used only when semantics permit

`unordered()` is an intermediate operation that relaxes the encounter order requirement, potentially enabling optimizations. It does **not** randomly shuffle data; it drops ordering constraints where appropriate.

Do not apply `unordered()` when:

- The source requires processing events in sequence.
- `takeWhile`/`dropWhile` must match a logical prefix.
- `limit` is used to take the meaningful first records.
- The output contract demands the "latest"/"first" record by source order.

### 17.5. Sorting by key and tie-breaker

If a report requires a deterministic top N, the comparator should include a stable tie-breaker:

~~~java
Comparator<RawEvent> ranking =
    Comparator.comparingLong(RawEvent::amountVnd)
        .reversed()
        .thenComparing(RawEvent::id);

List<RawEvent> top = accepted.stream()
    .sorted(ranking)
    .limit(3)
    .toList();
~~~

`RawEvent` and `accepted` here are declared in the Section 12 example. If two records share the same amount and ID yet differ in payload, a comparator cannot automatically detect a business ID conflict; perform separate identity/uniqueness checks.

## 18. Parallel Streams: never trade correctness for speed

Java supports:

~~~java
long total = amounts.parallelStream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
~~~

This snippet illustrates summation over `amounts` of non-negative values small enough not to overflow `long`; it is **not** a recommendation to enable parallel on every report.

### 18.1. When is parallel worth trying?

Parallelization can help when:

1. Data size is large enough to offset task splitting and result merging overhead.
2. Per-element transformations are relatively independent and **stateless**.
3. CPU headroom actually exists; do not force many threads onto an already saturated resource.
4. The reduction/collector satisfies **associativity/identity/combiner** rules.
5. There are no per-key ordering constraints or non-idempotent side effects.
6. Benchmarked with realistic workloads, verifying outputs match the sequential oracle.

### 18.2. Why can a reduction fail when parallelized?

~~~java
int result = Stream.of(10, 3, 2)
    .parallel()
    .reduce(0, (a, b) -> a - b);
~~~

Subtraction is not associative, so partitioning and combining splits can yield a different result from sequential execution. Similarly, a mutable `StringBuilder` used as identity or a shared `ArrayList` in `reduce` can corrupt data.

For aggregation operators, verify:

\[
\operatorname{combine}(
\operatorname{fold}(A),\operatorname{fold}(B))
=\operatorname{fold}(A\cup B)
\]

where `A,B` are properly partitioned subsets and the merge operation has valid semantics. This formula **does not automatically hold** for order-dependent operations like `SET`, `DELETE`, first-wins, or sequence gaps.

### 18.3. `groupingBy` and `groupingByConcurrent`

`Collectors.groupingBy` works in parallel streams via the collector's supplier/accumulator/combiner mechanism without requiring learners to mutate a shared `HashMap` manually. `groupingByConcurrent` can provide a concurrent collector when key grouping and semantics permit dropping ordering constraints.

However:

- Do not use a concurrent collector to **bypass per-key ordering** of stateful business updates.
- Do not let non-thread-safe mutable accumulators be shared across threads outside the collector contract.
- The resulting Map or value lists do not automatically have a stable iteration order.
- `groupingByConcurrent` does not mean downstream collectors or value objects can be mutated safely outside the collector.

### 18.4. `parallelStream` does not provide distributed processing

`parallelStream()` uses **intra-JVM** parallel execution, typically via fork/join. It does not provide:

- Safe sharing of source offsets across machines.
- Durable checkpoint/recovery and leader election.
- Watermarks, allowed lateness, or event-time windows.
- End-to-end backpressure across brokers/network/sinks.
- Exactly-once side effects on databases or external APIs.

In DATA_PROCESSING applications, using the Stream API inside a single worker is sensible; distributing reads, state handling, and output publication requires additional **system protocols**.

### 18.5. When can parallel actually be slower?

Parallel execution often underperforms when:

- The dataset is too small, so overhead outweighs work.
- The pipeline has multiple ordered stateful steps (`sorted`, ordered `distinct`, `limit`, `skip`).
- The source splits unevenly or has hot keys.
- Transformations are mainly blocking I/O and pooling/splitting is unmanaged.
- The sink/database is the bottleneck—adding workers only creates more retries/timeouts.
- Memory bandwidth or GC is already limiting.

**Enabling `.parallel()` is not a tool to fix queue depth or throughput without diagnosing the root cause.**

## 19. Complexity, Memory, and Operation Costs

A concise pipeline does not imply low runtime cost:

| Pipeline | Typical complexity | Resource risks |
| --- | --- | --- |
| `filter → map → count` | O(n) or optimized depending on source/pipeline | Cost of predicate/map |
| `mapToLong → reduce(sum)` | O(n) | Overflow if sum exceeds numeric range |
| `flatMap` | Proportional to total emitted elements | Cardinality can expand dramatically |
| `distinct → toList` | Expected O(n) with good hashing | Set retaining many seen values |
| `sorted → toList` | O(n log n) comparisons | Usually buffers most of the input |
| `groupingBy(key)` | Expected O(n) with hash map | Large key count and lists/accumulators |
| `sorted → limit(k)` | May still require sorting entire set | Does not guarantee O(k) memory |
| `limit(k)` on ordered source | May process fewer than n | Ordered parallel adds coordination overhead |
| `Files.lines → filter → count` | Proportional to lines read | File handle must close; I/O errors |

### 19.1. Optimize without changing semantics

Two questions must be answered separately:

- **Is the result correct?** Counts, source coverage, ordering, categories, aggregates, dedup, and totals are right.
- **Are the resources appropriate?** Heap, CPU, allocations, GC, I/O, throughput, latency, cardinality, and concurrency are within bounds.

Optimize the second only after verifying the first. For example, changing `sorted().limit(3)` to `limit(3).sorted()` may be faster, but **fails to return the top 3**, making it a logic bug.

### 19.2. You don't always need `toList()`

Common mistake:

~~~java
long total = events.stream()
    .filter(StreamPipelineDemo::valid)
    .toList() // Materializes the entire set just to sum it.
    .stream()
    .mapToLong(RawEvent::amountVnd)
    .sum();
~~~

If the goal is just the sum, you can write:

~~~java
long total = events.stream()
    .filter(StreamPipelineDemo::valid)
    .mapToLong(RawEvent::amountVnd)
    .reduce(0L, Math::addExact);
~~~

This assumes `events` is a `List<RawEvent>` and `valid` matches a business need to sum **all valid events**, not only `ACCEPT`. If business logic only sums ACCEPT, keep the status filter; **removing `.toList()` must never change the target element population**.

### 19.3. For large datasets: choose batch boundaries

When a source is too large to fit entirely in RAM:

- Read data in bounded batches/chunks.
- Use primitive streams and collectors/aggregations sized for tolerable key cardinality.
- With multiple workers, have each compute **partial aggregates** and merge via valid operations.
- For large sorts, use external sorting or an engine supporting spill; Stream API `.sorted()` does not automatically spill to disk.
- Monitor queue depth, memory bytes, and processing time; design backpressure between producers and consumers.
- When results must be recoverable, checkpoint state alongside source positions per contract.

**Memory optimizations must not drop rejected records or break reconciliation**, especially when batches contain invalid/dedup/conflict items needing separate tracking.

## 20. Exceptions, I/O, and Resource Lifecycle Management

In a real pipeline, errors can occur at:

1. **Source:** missing file, incomplete data, dropped network connection.
2. **Intermediate:** parse failure, `null`, schema mismatch, overflow, missing lookup.
3. **Terminal:** collector error on duplicate keys, sink rejection, memory limit, I/O commit timeout.

### 20.1. Java Streams do not automatically classify business exceptions

~~~java
long total = Stream.of("10", "20", "bad")
    .mapToLong(Long::parseLong)
    .sum();
// NumberFormatException at element "bad".
~~~

For untrusted data, use an explicit **validate/parse result** step reporting error counts and a quarantine policy:

~~~java
record ParseResult(String raw, OptionalLong parsed) {}

List<ParseResult> classified = Stream.of(
        "10", "20", "bad")
    .map(raw -> {
        try {
            return new ParseResult(
                raw,
                OptionalLong.of(Long.parseLong(raw)));
        } catch (NumberFormatException ex) {
            return new ParseResult(raw, OptionalLong.empty());
        }
    })
    .toList();

long invalid = classified.stream()
    .filter(r -> r.parsed().isEmpty())
    .count(); // 1

long totalValid = classified.stream()
    .filter(r -> r.parsed().isPresent())
    .mapToLong(r -> r.parsed().getAsLong())
    .reduce(0L, Math::addExact); // 30
~~~

This illustrates **classify-then-aggregate** on a small batch. On large data, materializing `List<ParseResult>` can consume too much RAM; use a collector holding counters, totals, bounded error samples, or source chunking. **Never drop `invalid` records simply because they cause `.mapToLong` to throw.**

### 20.2. Closing `Files.lines` after terminal

~~~java
static long nonBlankLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(
            file, StandardCharsets.UTF_8)) {
        return lines
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

The snippet requires importing `java.nio.file.*`, `java.nio.charset.StandardCharsets`, `java.io.IOException`, and `java.util.stream.Stream`.

Opening the file may throw a checked `IOException`, whereas I/O errors during Stream reading can surface when the terminal executes, e.g., as `UncheckedIOException` depending on API/implementation. Never assume "calling `Files.lines` succeeded" means the entire file was read successfully.

### 20.3. Catch exceptions inside `map` or outside terminal?

Two choices with different semantics:

- **Fail-fast:** a single bad line halts the batch; appropriate for data requiring strict all-or-nothing integrity.
- **Classify/quarantine:** per-record errors are captured as typed outcomes with reasons; the batch may continue if policy allows.

Example:

~~~java
List<String> data = List.of("12", "bad", "30");

// Fail-fast: NumberFormatException when terminal runs.
// long sum = data.stream()
//     .mapToLong(Long::parseLong)
//     .sum();
~~~

If the policy is "one bad record → send to quarantine, keep processing the rest," treat quarantine **as an output requiring delivery guarantees**, rather than just logging to the console inside `catch`.

### 20.4. `try-with-resources` does not replace sink transactions

Try-with-resources guarantees calling `close()` per Java semantics; it does not prove:

- Input was checkpointed alongside offsets.
- Output report files were `fsync`ed / atomically published.
- Database transactions committed properly.
- Broker acknowledged source positions.

Closing file handles is resource management; end-to-end correctness still requires source/sink contracts.

## 21. Java Streams vs Continuous Stream Processing

The name `Stream` can be misleading: the **Java Stream API is an in-JVM element-sequence processing abstraction**, not an automatic real-time event-processing engine.

### 21.1. Three usage contexts

| Context | What does Stream API help with? | What you still must design |
| --- | --- | --- |
| Finite batch | Filtering, mapping, flattening, grouping, aggregating batch data | Manifest, retries, checkpoints, memory quotas, result publishing |
| Micro-batch | Processing lists/chunks in an epoch, collecting partials | Epoch offsets, idempotent outputs, recovery |
| Continuous streaming | Processing batches of events pulled into the JVM | Backpressure, state, watermarks, lateness, source/sink ACKs |
| Distributed | Local per-record/partition processing inside each worker | Partition ownership, network shuffle, checkpoints, fencing, merges |

### 21.2. An infinite `Stream.generate` is not an event-stream system

~~~java
// Generates an unbounded stream of values.
Stream<Long> endless = Stream.iterate(
    0L, n -> n + 1L);
~~~

Even though it can generate elements forever, `endless` **has no**:

- Event timestamps or watermarks.
- Window assignments or allowed lateness.
- Partitioned source offsets/checkpoints.
- Dedup or idempotent sinks.
- Pipeline-wide backpressure.

Do not run `endless.toList()`, as it has no termination point and can exhaust memory indefinitely. To illustrate a finite batch, add `.limit(n)` or a bounded source condition.

### 21.3. Event time differs from encounter order

A `List<Event>` has encounter order by append order, yet `eventTime` may not be monotonic:

~~~text
event E1: receive order 1, eventTime=10:04
event E2: receive order 2, eventTime=10:01
event E3: receive order 3, eventTime=10:03
~~~

Calling `.sorted(Comparator.comparing(Event::eventTime))` can reorder **within a finite batch**, but does not solve late events, event-time windows, or watermarks on an unbounded stream.

If state relies on **entity version** or broker offset ordering, sorting by event time can even **invert business sequences**. Know exactly which ordering criterion the contract requires.

### 21.4. Window aggregation is not just `groupingBy(date)`

For a frozen batch:

~~~java
Map<LocalDate, Long> dailyCounts = events.stream()
    .collect(Collectors.groupingBy(
        event -> event.eventTime()
            .atZone(ZoneOffset.UTC)
            .toLocalDate(),
        TreeMap::new,
        Collectors.counting()));
~~~

This snippet assumes `Event` exposes an `Instant` `eventTime()`, and intentionally computes dates in UTC. It builds **daily buckets for data currently in one batch**.

For an event stream:

- Which date is computed under which timezone?
- When is an **ON_TIME** result emitted?
- For how long can late events update a window?
- When is **FINAL** emitted and state evicted?
- On checkpoint recovery, are emitted output versions duplicated?

`groupingBy` does not answer these questions; they belong to the **windowing/stream processing contract**.

### 21.5. Do not overuse Streams when a `for` loop is clearer

The Stream API excels at pure transformations, filtering, and clear aggregations. Yet some problems are far more readable with loops:

- State machines with many branches and transitions.
- Recording per-event failure reasons within a transaction.
- Advancing source offsets over prefixes with gaps/replays.
- Precise manipulation of an `Iterator` or specialized resource.
- Profiled hot paths where a simple loop is cleaner and thoroughly tested.

**The goal is correctness and maintainability**, not forcing every `for` loop into `stream()` at all costs.

## 22. Testing Stream Pipelines Layer by Layer

A demo with expected output is a starting point. Production code requires testing **how input sets are defined**, **intermediate outcomes**, **order independence where permitted by contract**, and **edge cases**.

### 22.1. Minimum test matrix

| Test | Input/condition | What to verify |
| --- | --- | --- |
| Empty source | `List.of()` | `count=0`, reduce identity, empty Optional |
| Single valid record | Positive ACCEPT amount | Included in accepted, accurate total |
| Single REJECT record | Valid REJECT status | Excluded from sum, rejected incremented |
| Single INVALID record | amount=0 / blank ID | Excluded from sum, invalid incremented |
| Repeated tags | One event with duplicate tags | `flatMap` then `distinct` deduplicates at tag level |
| Multiple regions | NORTH/SOUTH/EAST | `groupingBy` groups accurately |
| `long` boundary sum | Large numbers near `Long.MAX_VALUE` | `Math.addExact` detects overflow |
| Top N with ties | Equal amounts | ID tie-breaker ensures deterministic order |
| Unordered source | `HashSet` | Do not assume `findFirst` is business-first |
| `limit` before/after `sorted` | Largest value at end | Detects semantic shift |
| Stream reuse | Two terminals on same Stream | Design forbids reuse |
| Side effects in `peek` | Optimized `count()` terminal | Do not depend on `peek` invocation counts |
| Parallel reduction | Multiple workers/chunks | Output matches sequential oracle when operators are valid |
| Collector duplicate key | `toMap` with colliding keys | Merges per business rule or throws error |
| I/O source | Corrupt/truncated file | `try-with-resources` and error policy applied |
| Input mutation | Mutable source modified during traversal | Contract prevents it or uses snapshot |

### 22.2. Sequential oracle and business reconciliation

To catch bugs, maintain an independent computation using a simple loop:

~~~java
long oracleTotal = 0L;
for (RawEvent e : input) {
    if (StreamPipelineDemo.valid(e)
            && "ACCEPT".equals(e.status())) {
        oracleTotal = Math.addExact(
            oracleTotal, e.amountVnd());
    }
}
~~~

Compare it against:

~~~java
long streamTotal = input.stream()
    .filter(StreamPipelineDemo::valid)
    .filter(e -> "ACCEPT".equals(e.status()))
    .mapToLong(RawEvent::amountVnd)
    .reduce(0L, Math::addExact);
~~~

If both share the **same buggy predicate**, both will produce the same wrong answer. Therefore also include **hand-computed datasets** as in Section 11 and dedicated tests for `valid` constraints.

### 22.3. Metamorphic tests

Input transformations that should not alter results when the contract allows:

1. **Reordering input** leaves `amountByRegion` and `grandTotal` unchanged when addition and classification are order-independent and free of ordering state.
2. **Splitting input into two parts** and merging regional partial sums gives the same result when sums/merges are valid.
3. **Adding a valid REJECT record** increments `rejected` by 1 without changing accepted totals.
4. **Adding an INVALID record** increments `invalid` by 1 without changing accepted totals.
5. **Duplicating a tag on the same event** does not change `uniqueTags` after `distinct`.
6. **Changing `List` implementation** while preserving encounter order does not change top N with a tie-breaker.
7. **Changing worker count** does not change totals when the pipeline satisfies parallel reduction rules.

**Never blindly permute inputs** for pipelines with `findFirst`, unsorted `limit`, sequence-based keyed updates, or `takeWhile`: their semantics depend on order.

### 22.4. Checking invariants

For the eight-event example:

\[
Received=Accepted+Rejected+Invalid
\]

and:

\[
GrandTotal=\sum_{region} AmountByRegion[region]
\]

Additionally:

\[
Accepted=\sum_{region} CountByRegion[region]
\]

These equations catch dropped or double-counted branches. However, **internal sum reconciliation does not prove the source manifest is complete**: if an entire partition is missing while internal counts still add up, the report remains wrong relative to the expected source.

### 22.5. Testing exceptions and resources

Do not test only clean data:

- Unparseable string → categorized as error/invalid.
- `Collectors.toMap` duplicate key → defined merge or expected exception.
- Truncated source file → I/O exception is not swallowed.
- Multiplication/addition overflow → job stops or routes per policy.
- Collector output with massive key count → resource limits and fallback strategy.
- Empty `findFirst` → no unchecked `.get()`.

In batch/streaming systems, also verify that **sources are not ACKed and sinks are not committed** until results are fully verified.

## 23. Common Misconceptions and Pitfalls

| Misconception / pitfall | Consequence | Fix |
| --- | --- | --- |
| "`Stream` is a new `List`." | Assumes data has been copied | Stream describes traversal; use terminal to materialize results |
| "Calling `filter` traverses the source immediately." | Misunderstands lazy evaluation | Terminal triggers required execution |
| "Every terminal traverses all data." | Miscounts side effects | `findFirst`, `anyMatch`, `limit` can stop early |
| "`count()` always calls `peek` for every item." | Missing metrics/audits | Never place mandatory logic in `peek` |
| "A Stream can be reused like a List." | `IllegalStateException`/contract violation | Create a new Stream from a stable source |
| "`map` and `flatMap` both return one element." | Wrong nesting level | `map` 1→1; `flatMap` 1→0..n |
| "`distinct` understands `eventId` automatically." | Fails business dedup | Define identity; use state/store per contract |
| "`HashSet` has stable ordering." | Unexpected `limit/findFirst` results | Sort by deterministic key or use ordered source |
| "`takeWhile` is like `filter`." | Drops elements after prefix | Distinguish prefix from whole-set predicate |
| "`limit(3).sorted()` gives top 3." | Drops larger values appearing later | `sorted(comparator).limit(3)` |
| "`toList()` always returns a mutable List." | `UnsupportedOperationException` | Use `toCollection(ArrayList::new)` when mutable needed |
| "`Collectors.toList()` guarantees `ArrayList`." | Implementation dependence | Choose collector matching contract |
| "`toMap` automatically keeps newest on duplicate keys." | Exception or wrong overwrite | Define duplicate/merge policy explicitly |
| "`reduce` with subtraction works the same in parallel." | Wrong due to non-associativity | Use valid associative operators |
| "`reduce` with a mutable `ArrayList` is good for collecting." | Data race / mutated identity | Use collector / `toList` |
| "`parallelStream` is always faster." | Overhead, contention, GC | Benchmark and compare with oracle |
| "`forEach` on parallel follows List order." | Out-of-order side effects | `forEachOrdered` when contract requires |
| "`parallelStream` is a distributed stream engine." | Missing checkpoints/backpressure | Design source, state, sink, and recovery separately |
| "`Files.lines(...).count()` auto-closes the file." | Resource leak | Try-with-resources |
| "`groupingBy` is always O(1) RAM." | OOM on high key cardinality | Monitor cardinality; bounded chunks / state stores |
| "Infinite `Stream.generate` with `toList` is fine." | Never finishes / OOM | Bounds and cancellation |
| "Filtering out invalid records handles errors." | Loses audit/quarantine branch | Classify and reconcile |
| "A right grand total is enough." | Offsetting per-region errors | Reconcile per key/region and source coverage |
| "`Map.of` accepts null." | `NullPointerException` constructing map | Validate inputs and model missing values |
| "Java Stream result means sink committed." | Lost/duplicated output on retry | Publication/idempotency/checkpoint contracts |

## 24. Self-Check

### Questions

1. In `input.stream().filter(p).map(f).toList()`, what are the source, intermediate, and terminal operations?
2. Must a Stream pipeline have an intermediate operation? How many terminal operations can be called on one Stream object?
3. When writing `Stream<String> s = list.stream().filter(p);`, has the result set been materialized?
4. Why can a `List` create multiple new Streams, while one Stream object after a terminal cannot be reused?
5. How do `List.of(...)` and `HashSet` differ regarding encounter order?
6. Distinguish `Arrays.stream(int[])` from `Stream.of(intArray)`.
7. What values does `IntStream.range(0,4)` produce? How does `rangeClosed(0,4)` differ?
8. How many elements does `Stream.ofNullable(null)` create?
9. Why can an unbounded `Stream.generate(...).toList()` be dangerous?
10. How do `filter` and `map` differ in cardinality and element type?
11. An order has `List<String> skus`. When do you need `flatMap` instead of `map`?
12. When running `flatMap → distinct → sorted`, why does the order of the three steps matter?
13. What criterion does `distinct` use? Does it understand business `eventId` automatically?
14. Why does `takeWhile(n -> n % 2 == 0)` on `[2,4,7,6]` differ from `filter`?
15. How does `sorted().limit(3)` differ from `limit(3).sorted()`?
16. Why add `thenComparing(id)` when records have equal amounts?
17. What does `findFirst()` return if the Stream is empty?
18. On an empty Stream, what do `anyMatch`, `allMatch`, and `noneMatch` return?
19. Does `Stream.toList()` (Java 16+) allow calling `add()`? How do you obtain a mutable `ArrayList` when needed?
20. Compute the sum of `[10,20,30]` using `reduce`; what is the identity of addition?
21. Is subtraction suitable for parallel reduction? Why or why not?
22. What happens when `Collectors.toMap` encounters duplicate keys without a merge function?
23. In `groupingBy`, what roles do the classifier, map factory, and downstream collector play?
24. Why can `peek` not be used as a mandatory counter/audit hook?
25. For the eight raw events example, compute `received`, `accepted`, `rejected`, `invalid`, per-region amounts, and grand total.
26. In the example, which events are the top 3 by descending amount and ascending ID? What is the unique tags set for the ACCEPT branch?
27. Why are E03 and E06 both excluded from `accepted`, yet must be reported with two different reasons?
28. Why does `parallelStream` not automatically guarantee better performance or distributed exactly-once processing?
29. How do `forEach` and `forEachOrdered` differ on parallel streams?
30. Why does calling a terminal on `Files.lines` not replace `try-with-resources`?
31. When can `groupingBy` cause unbounded heap growth with data?
32. Can `count()` skip calling `peek` even when a terminal runs? Explain.
33. The source is empty, yet the manifest expects 10,000 records. Can total 0 be published as "correct"?
34. When invalid records are dropped via `filter`, have quarantine and source ACK obligations been fulfilled?
35. A batch has right per-region totals, yet the input missed one partition. Does `grandTotal == sum(byRegion)` prove the result is right?
36. Before running the same pipeline across two workers, what conditions must be verified?

### Suggested Answers

1. `input.stream()` is the source; `filter` and `map` are intermediates; `toList()` is the terminal.
2. Intermediates are optional. A Stream object must have only **one terminal**, after which it is considered consumed.
3. **No.** This is a lazy pipeline; no terminal has created the result list yet.
4. `List` is a re-traversable container; Stream is a **single-use** traversal pipeline.
5. `List` has positional encounter order; `HashSet` does not guarantee an order usable as a contract.
6. `Arrays.stream(int[])` creates an **`IntStream` of integers**; `Stream.of(intArray)` creates a **Stream with one element that is the entire array**.
7. `range(0,4)` → `[0,1,2,3]`; `rangeClosed` adds `4`.
8. **0 elements**.
9. The source may have no stopping point, while the terminal requires all data, so it **never completes / runs out of RAM**.
10. `filter` emits 0 or 1 occurrences of each element, keeping the same type; `map` transforms 1 element into 1 element, potentially changing type.
11. When each SKU must be an individual stream element rather than producing `Stream<List<String>>`.
12. `flatMap` flattens, `distinct` deduplicates values, `sorted` orders; changing order can alter logic/cost (especially relative to `limit`).
13. By `equals`/`hashCode`; **no**, you must define business identity separately when deduplicating events.
14. `takeWhile` takes only the prefix `[2,4]`; `filter` takes `[2,4,6]`.
15. `sorted → limit` finds the top 3 across all elements; `limit → sorted` ranks only **the first 3 elements**.
16. So results are deterministic when amounts tie, without depending on arbitrary input order.
17. `Optional.empty()` of `Optional<T>`; missing elements must be handled.
18. `anyMatch=false`, `allMatch=true`, `noneMatch=true`.
19. **No**, `Stream.toList()` returns a structurally unmodifiable list; use `collect(Collectors.toCollection(ArrayList::new))` if mutable is needed.
20. `LongStream.of(10,20,30).reduce(0L,Math::addExact)` → **60**; identity is **0**.
21. No, subtraction is non-associative, so results depend on grouping/splitting.
22. Typically **`IllegalStateException`** due to duplicate keys; provide a merge function only when contract permits.
23. Classifier picks the group key; map factory chooses the map implementation; downstream collector computes each group's aggregated value.
24. Because intermediates are lazy and may be skipped due to optimizations/short-circuiting; side effects are not guaranteed to run as business logic requires.
25. **8 = 6 ACCEPTED + 1 REJECTED + 1 INVALID**; `EAST=200,NORTH=150,SOUTH=150`, total **500 VND**.
26. **E07:200, E01:120, E02:80**; tags **`[core,mobile,retail]`**.
27. E03 is a valid **REJECT**, whereas E06 is **INVALID** due to amount=0; the two branches must be tracked separately.
28. Parallel execution has overhead and requires valid operators; distributed checkpoints, broker offsets, watermarks, and sink commits are not provided by `parallelStream()`.
29. `forEach` does not guarantee order in parallel; `forEachOrdered` respects encounter order on ordered sources, with corresponding synchronization cost.
30. Terminals do not automatically close file handles; close the stream via `try-with-resources`.
31. When key cardinality is large, or a downstream collector retains lists of elements per key; Streams do not automatically spill to disk.
32. **Yes.** If the source is SIZED and the pipeline allows computing count from size, Java can optimize away traversal, so `peek` is not a guaranteed hook.
33. **No.** Stream output can be 0, yet source coverage was not met; report `MISSING_INPUT` or appropriate failure status.
34. **Not yet.** `filter` only omits items from the result pipeline; quarantine, audit, and ACKs require dedicated output/commit contracts.
35. **No.** Internal invariants can hold even with missing input; check source/manifest per partition.
36. Verify lambda independence and non-interference, associativity/identity/combiner, per-key ordering, memory/CPU, equivalence to sequential oracle, and downstream impact.

## 25. Summary and Application Principles

### 25.1. Three layers to remember

| Component | Design question | Examples |
| --- | --- | --- |
| **Source** | Where do elements come from? Is there ordering, a snapshot, or a resource to close? | `List.stream()`, `Arrays.stream`, `IntStream.range`, `Files.lines` |
| **Intermediate** | How is each element filtered, transformed, flattened, deduplicated, or sorted? | `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit` |
| **Terminal** | Do you want a count, a single value, a grouped map, or an action? | `count`, `reduce`, `collect`, `toList`, `findFirst`, `forEach` |

### 25.2. Checklist when reading or writing a pipeline

1. **Is the source frozen?** Array, immutable List, file/log snapshot, or an I/O source requiring closing?
2. **Can inputs be empty/null/invalid?** Classify them and define an error policy.
3. **Which steps are intermediate?** Do not expect them to have run without a terminal.
4. **Which steps are stateful/order-dependent?** `distinct`, `sorted`, `limit`, `takeWhile` can alter semantics/cost.
5. **Are there lambda side effects?** Avoid mutating sources, external counters, or writing sinks inside `peek`.
6. **Is there overflow risk?** Monetary amounts and counters need proper numeric types, scale, and checked addition.
7. **Is the right terminal chosen?** `count` for counts, `reduce` for folds, `collect` for grouping, `findFirst` for optional elements.
8. **Is a Stream being reused?** If two results are needed, build a new pipeline from a re-traversable source or use a shared collector.
9. **Is reconciliation present?** Counts, per-key/region totals, and source manifests must match.
10. **Is parallelism needed?** Try it only after verifying associativity, identity, ordering, and output equivalence.
11. **Are there long-lived sources or sinks?** Design checkpoints/backpressure/idempotency at the system level; the Java Stream API does not handle that automatically.

### 25.3. Key Takeaways

- **Sources initiate pipelines**; **intermediate operations describe usually lazy transformations**; **terminal operations consume the Stream to produce results**. All three layers must be clearly recognized.
- **A Stream is not a List**, not an automatically created snapshot, and **cannot be reused after a terminal operation**.
- **`filter` selects**, **`map` transforms 1→1**, **`flatMap` flattens 1→0..n**, while **`distinct`/`sorted`** may maintain state and consume memory.
- **`limit`/`skip`/`takeWhile` depend on order**; reordering operations can change the result set, not just performance.
- **Terminal operations must fit the goal**: `collect` for grouped tables, `reduce` for combining operations with identity/associativity, `count` for counts, `findFirst` for optional results.
- **Never place mandatory logic in `peek` or intermediate side effects**; never mutate a source collection while a stream is traversing it.
- **Primitive streams** are convenient for arithmetic, yet you must still guard against overflow, decimal precision issues, and business-unit rules.
- **Parallel streams only parallelize within the JVM**, and are not a distributed streaming platform with checkpoints/watermarks/recovery.
- **Correctness must be proven via source coverage, classification branches, per-key totals, and reconciliation**, not merely a plausible-looking `grandTotal`.

In **DATA_PROCESSING**, accurately understanding **sources, intermediate operations, and terminal operations** enables learners to build **clear and verifiable** normalization, filtering, transformation, grouping, join, and aggregation pipelines with Java Collections and the Stream API. As problems scale to large batches, continuous streaming, or distributed systems, Stream structures remain useful **inside each processing step**, while guarantees against data loss/duplication, state, time, errors, backpressure, and result publication require dedicated system contracts.

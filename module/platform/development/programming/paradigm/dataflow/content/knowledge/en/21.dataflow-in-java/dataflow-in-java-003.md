# Java Stream Pipelines as a Representation of Transformation Chains

## 1. From Transformation Chains to Pipelines

In dataflow programming, we describe data flowing through a sequence of transformations: reading data, filtering records, transforming structures, merging streams, aggregating, and emitting results. Rather than writing one large loop containing every condition, we express each step as chained operations.

Java Streams provide such a representation in the standard library. A pipeline typically has three parts:

1. **Source:** where elements come from, such as a Collection, array, file, or generator.
2. **Intermediate operations:** transformations such as filter, map, flatMap, distinct, and sorted.
3. **Terminal operation:** an operation that triggers traversal and produces a result, such as collect, reduce, count, or forEach.

Example:

```java
List<String> names = List.of("An", "Binh", "Chi", "Dung");

List<String> result = names.stream()
    .filter(name -> name.length() >= 3)
    .map(String::toUpperCase)
    .sorted()
    .toList();
```

The pipeline reads names from the source, removes names that are too short, converts the remaining ones to uppercase, sorts them, and builds a List. Each operation expresses a distinct step, making it easy to read, modify, and test.

This lesson belongs to the **Dataflow in Java** chapter of the **DATAFLOW_PROGRAMMING** module. We will examine how Java Streams express transformation chains, how pipelines execute, how data is combined and aggregated, the impact of ordering and parallelism, and the limits of Streams compared to distributed dataflow or streaming systems.

After this lesson, you will be able to:

1. Identify sources, intermediate operations, and terminal operations.
2. Explain lazy evaluation and when a pipeline actually executes.
3. Distinguish stateless operations from stateful operations.
4. Choose appropriate map, flatMap, filter, reduce, and Collector operations.
5. Explain encounter order, short-circuiting, and how pipelines stop early.
6. Understand how Spliterator supports traversing and splitting data sources.
7. Use parallel streams safely when computations are suitable.
8. Avoid side effects, incorrect mutable reductions, and Stream reuse.
9. Recognize the limitations of Java Streams compared to Reactive Streams and distributed dataflow.

## 2. Structure of a Stream Pipeline

A Stream is not a collection that holds data. It is an abstraction describing how elements are retrieved from a source and processed.

```mermaid
flowchart LR
    A["Source<br/>Collection / Array / File"] --> B["Intermediate operations<br/>filter → map → flatMap"]
    B --> C["Terminal operation<br/>collect / reduce / count"]
    C --> D["Result or side effect"]
```

### 2.1. Source

A source supplies elements to the pipeline. Common sources:

| Source | How to create Stream | Characteristics |
|---|---|---|
| Collection | `collection.stream()` | Has encounter order if the collection is ordered |
| Array | `Arrays.stream(array)` | Suitable for in-memory data |
| Discrete values | `Stream.of(a, b, c)` | Creates a stream from a few elements |
| Generator | `Stream.generate(supplier)` | Can create an infinite stream |
| Sequence | `Stream.iterate(seed, next)` | Generates elements according to a rule |
| File lines | `Files.lines(path)` | Reads lazily, requires closing resources |
| Primitive array | `IntStream.of(...)` or `Arrays.stream(ints)` | Avoids boxing for primitives |

A source can be finite or infinite. Pipelines over infinite sources require a bounding operation or a terminal operation capable of short-circuiting.

### 2.2. Intermediate Operations

An intermediate operation takes a Stream and returns a new Stream. It describes the next step in the pipeline and usually does not traverse the source immediately.

Examples:
- `filter`: retains elements matching a predicate.
- `map`: transforms each element into another value.
- `flatMap`: transforms each element into a stream and flattens them.
- `distinct`: removes duplicate elements using equals.
- `sorted`: sorts according to natural order or a comparator.
- `limit` and `skip`: limits or skips a number of elements.
- `peek`: observes elements flowing through the pipeline, primarily for debugging.
- `takeWhile` and `dropWhile`: takes or drops the leading prefix based on a predicate.
- `mapMulti`: emits zero or more elements from one input without creating a child Stream per input.

### 2.3. Terminal Operations

A terminal operation ends the pipeline and triggers traversal:

| Operation | Result |
|---|---|
| `toList()` | Unmodifiable List containing results |
| `collect(collector)` | Result according to the Collector |
| `reduce(...)` | Combines elements into a single value |
| `count()` | Number of elements |
| `forEach(...)` | Performs an action on each element |
| `forEachOrdered(...)` | Performs an action in encounter order if present |
| `findFirst()` | First element in encounter order |
| `findAny()` | Any element |
| `anyMatch`, `allMatch`, `noneMatch` | Checks a predicate |
| `min`, `max` | Minimum/maximum element |

A pipeline with only intermediate operations and no terminal operation usually performs no data processing work.

## 3. Lazy Evaluation: Describe First, Execute When Needed

Java Streams use lazy evaluation for intermediate operations. When calling filter or map, the pipeline is configured; source traversal typically begins only when a terminal operation is called.

```java
List<Integer> values = List.of(1, 2, 3, 4);

Stream<Integer> pipeline = values.stream()
    .filter(value -> {
        System.out.println("filter " + value);
        return value % 2 == 0;
    })
    .map(value -> {
        System.out.println("map " + value);
        return value * 10;
    });

// No elements have been processed yet here.
List<Integer> result = pipeline.toList();
```

When `toList()` is invoked, source traversal begins. With element-by-element execution, one element can pass through filter and then map before the next element is processed. The runtime does not need to allocate an intermediate List after every operation.

### 3.1. Why Lazy Evaluation Is Useful

- Avoids computing elements that may not be needed.
- Can stop early once the terminal operation has enough results.
- Reduces the need for intermediate collections.
- Allows describing a pipeline before deciding how to traverse it.
- Gives the runtime opportunities to fuse multiple steps into a single traversal.

### 3.2. Intermediate Operations Do Not Always Run

```java
Stream<String> pipeline = Stream.of("a", "bb", "ccc")
    .filter(value -> {
        System.out.println("filter: " + value);
        return value.length() > 1;
    });

// Without a terminal operation, filter has not executed.
```

If there is no terminal operation, no result is requested from the pipeline. Do not place mandatory business logic or important side effects inside an intermediate operation assuming it is guaranteed to run.

### 3.3. Pipelines Often Process Element-by-Element

With filter, map, and forEach, the runtime can often send one element through filter and map and then to the terminal action, rather than materializing the entire output of filter before running map across it.

This reduces allocations and latency. However, stateful operations like sorted may need to collect or buffer many elements before emitting output. Do not assume every pipeline is a simple single-pass loop.

## 4. Stateless and Stateful Intermediate Operations

An important way to read a pipeline is checking whether an operation needs to remember state across elements.

### 4.1. Stateless Operations

A stateless operation processes an element without its result depending on previous elements in the same stage.

Examples:
- map
- filter
- flatMap
- mapMulti
- peek

They can typically process each element immediately as the source supplies it.

### 4.2. Stateful Operations

A stateful operation must retain information across multiple elements or inspect a large portion of the source before emitting results.

Examples:
- distinct needs to remember values already seen.
- sorted needs to sort the set of elements.
- limit and skip need to count positions in encounter order.
- takeWhile and dropWhile need to track predicate state at the start of the sequence.

distinct over a large source can hold a considerable set of values in memory. sorted typically needs to buffer data before emitting output. These steps can increase memory usage, latency, and complexity when running in parallel.

### 4.3. Pipeline Illustration

```mermaid
flowchart LR
    S[Source] --> F["filter<br/>stateless"]
    F --> M["map<br/>stateless"]
    M --> D["distinct<br/>stateful"]
    D --> O["sorted<br/>stateful"]
    O --> T["toList<br/>terminal"]
```

If the input dataset is very large, consider whether distinct or sorted is truly needed across the entire dataset, or whether filtering, partitioning, or aggregating can happen earlier.

## 5. Choosing map, flatMap, and mapMulti

All three operations transform data, yet describe different input/output relationships.

### 5.1. map: One Input to One Output

```java
List<String> upper = List.of("an", "binh")
    .stream()
    .map(String::toUpperCase)
    .toList();
```

map fits when each input element produces exactly one output value.

### 5.2. flatMap: One Input to a Sub-Stream

Suppose each order has multiple product lines. We want to produce a stream containing all lines:

```java
List<Order> orders = loadOrders();

List<Line> allLines = orders.stream()
    .flatMap(order -> order.lines().stream())
    .toList();
```

Using map would result in a nested Stream. flatMap flattens the sub-streams into a single stream.

### 5.3. mapMulti: Emitting Multiple Outputs Directly

Available since Java 16, mapMulti is useful when one input produces zero or more outputs and we want to avoid creating a child Stream per input.

```java
List<Integer> positiveFactors = Stream.of(12, 15, 20)
    .<Integer>mapMulti((number, downstream) -> {
        for (int candidate = 1; candidate <= number; candidate++) {
            if (number % candidate == 0) {
                downstream.accept(candidate);
            }
        }
    })
    .filter(value -> value > 1)
    .toList();
```

mapMulti fits multi-output emissions with simple logic. When composing complex streams or handling nested sources, flatMap is often more readable.

### 5.4. Which Operation to Use When?

| Need | Operation |
|---|---|
| One record to one transformed record | map |
| One record to a child collection/Stream | flatMap |
| One record emitting zero or more outputs via consumer | mapMulti |
| Keep or drop records | filter |
| Transform and then filter out nulls | Can use mapMulti or Optional.stream() combined with flatMap |

Avoid using map to create nested structures and then writing manual flattening steps when flatMap directly expresses the intent.

## 6. Composing Pipelines with Filters and Transformations

A pipeline often chains multiple transformations. Operation order affects how many elements are processed and semantics.

Suppose we have a list of transactions:
- Remove cancelled transactions.
- Keep only transactions above a threshold.
- Normalize currency or status.
- Convert into reporting records.

```java
List<TransactionView> views = transactions.stream()
    .filter(tx -> tx.status() == Status.SETTLED)
    .filter(tx -> tx.amount().signum() > 0)
    .map(tx -> new TransactionView(
        tx.id(),
        tx.accountId(),
        tx.amount().setScale(2, RoundingMode.HALF_UP)
    ))
    .toList();
```

Placing highly selective filters earlier can reduce the number of elements processed by subsequent operations. However, only reorder if the semantics remain equivalent. If a predicate depends on side effects, current time, randomness, or mutable state, reordering can alter the result.

### 6.1. Transformations Should Be Deterministic

An ideal map operation returns the same output for the same input and configuration. If a transformation calls APIs, reads a clock, or mutates global state, re-running or parallelizing can yield different results.

For replayable data, pass dependencies as inputs or attach explicit versions/snapshots. Do not let a pipeline depend on an external value that changes between runs without recording it.

### 6.2. Null and Optional

Java Streams allow null elements in some sources, yet many operations or method references can throw NullPointerException. Define null semantics at the source, use explicit validation, and consider Optional.stream() when a transformation returns Optional.

Do not use filter(Objects::nonNull) as a way to hide all data errors without a policy for dropped records.

## 7. Terminal Operations and Ending a Pipeline

The terminal operation determines how the pipeline produces a result or performs an action.

### 7.1. collect and toList

toList() fits when you need all results as a List. collect() fits when you need result structures like Map, Set, grouping, or custom Collectors.

```java
Map<String, List<Order>> ordersByAccount = orders.stream()
    .collect(Collectors.groupingBy(Order::accountId));
```

Collectors.groupingBy groups orders by account ID. The result is a Map where each key holds the corresponding list of orders.

### 7.2. reduce

reduce combines elements into a single result:

```java
int totalLength = Stream.of("data", "flow", "java")
    .mapToInt(String::length)
    .sum();

BigDecimal total = amounts.stream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

The combining operation used for reduction must be associative so the result does not depend on grouping, especially when running in parallel. Subtraction or delimited string concatenation done inconsistently can yield different results when grouping changes.

### 7.3. Short-Circuit Terminal Operations

Some terminal operations can stop once enough information is found:
- findFirst or findAny upon finding a matching element.
- anyMatch upon encountering an element satisfying the predicate.
- allMatch upon encountering an element failing the predicate.
- noneMatch upon encountering an element satisfying the predicate.

Short-circuiting is especially useful for large or infinite streams, though not all parallel pipelines stop instantaneously across every worker. The runtime must coordinate stopping remaining branches.

## 8. Collector and Mutable Reduction

A Collector describes how to accumulate elements into a result container. Its main components are:
- Supplier creates the initial container.
- Accumulator adds an element to the container.
- Combiner merges two containers when needed.
- Finisher transforms the container into the final result if necessary.
- Characteristics describe properties such as concurrent or unordered.

### 8.1. Grouping and Aggregation

```java
Map<String, Long> countByStatus = orders.stream()
    .collect(Collectors.groupingBy(
        Order::status,
        Collectors.counting()
    ));

Map<String, BigDecimal> amountByAccount = orders.stream()
    .collect(Collectors.groupingBy(
        Order::accountId,
        Collectors.reducing(
            BigDecimal.ZERO,
            order -> order.lines().stream()
                .map(line -> line.unitPrice().multiply(
                    BigDecimal.valueOf(line.quantity())
                ))
                .reduce(BigDecimal.ZERO, BigDecimal::add),
            BigDecimal::add
        )
    ));
```

The first pipeline counts orders by status. The second computes total amount per account.

### 8.2. Why Is collect Different from reduce?

reduce fits combining values into a single result via an associative operation. collect fits accumulating into a mutable container such as a List, Set, Map, or custom structure.

Do not write reduce by mutating a shared ArrayList inside the accumulator. In parallel execution, branches can modify the same container concurrently, causing race conditions or wrong results. Use standard Collectors or build a Collector with proper supplier/accumulator/combiner functions.

### 8.3. groupingBy and groupingByConcurrent

groupingBy generally creates separate maps for parallel branches and then merges them. groupingByConcurrent can use a concurrent map and suits some parallel pipelines that do not require encounter order.

A concurrent collector is not automatically faster. Contention on hot keys can degrade performance; measure against actual key distributions.

## 9. Encounter Order and Ordering Semantics

Encounter order is the element order defined by the source or maintained by the pipeline. A List typically has encounter order; a HashSet does not promise a stable order that applications can rely on.

Operations that may depend on encounter order:
- findFirst
- forEachOrdered
- limit and skip on ordered streams
- takeWhile and dropWhile
- sorted

### 9.1. forEach and forEachOrdered

In a parallel stream, forEach does not guarantee actions run in encounter order. forEachOrdered preserves observable result ordering, but can reduce parallel execution opportunities or increase coordination overhead.

### 9.2. findFirst and findAny

findFirst must return the first element in encounter order if the source is ordered. findAny allows the runtime to return any matching element, which can be advantageous in parallel execution.

If business logic does not need ordering, do not impose unnecessary order constraints. If ordering is required, keep explicit semantics rather than relying on incidental worker ordering.

### 9.3. unordered()

unordered() informs the runtime that the pipeline does not need to preserve encounter order from that point onward. It can help some parallel operations such as distinct or limit, but should only be used when order is genuinely irrelevant to the business result.

## 10. Spliterator: Data Sources and Work Splitting

Streams typically fetch data via a Spliterator. A Spliterator supports:
- tryAdvance: passes the next element to a consumer.
- forEachRemaining: traverses the remaining elements.
- trySplit: partitions a portion of the data for parallel processing.
- estimateSize: estimates remaining elements.
- characteristics: describes source properties.

Important characteristics:

| Characteristic | Meaning |
|---|---|
| ORDERED | Has an encounter order |
| DISTINCT | Elements are unique per source semantics |
| SORTED | Source has a sorted order |
| SIZED | Exact remaining size is known |
| SUBSIZED | Split parts also have known sizes |
| NONNULL | Source contains no nulls |
| IMMUTABLE | Source does not change during traversal |
| CONCURRENT | Source supports concurrent modification per contract |

### 10.1. Why Splitting Capability Matters

Parallel streams need to split the source into parts for multiple tasks to process. ArrayList or arrays typically split well because index ranges can be determined. An iterator or sequential I/O source may be hard to split evenly, preventing parallel streams from speeding up or even making them slower.

### 10.2. Custom Spliterator

You can write a custom Spliterator for a custom data source, provided you uphold the contract for size estimates, characteristics, splitting, and traversal. Misdeclaring SIZED, SORTED, or CONCURRENT can cause the runtime to optimize on false assumptions and produce incorrect results.

Only create a custom Spliterator when the source has clear semantics and measurements show default traversal is inadequate.

## 11. Parallel Streams: When Are They Beneficial?

Calling parallelStream() or parallel() lets the runtime divide work into tasks. With a well-splittable source and heavy enough computation, multiple cores can process elements concurrently.

```java
long total = values.parallelStream()
    .filter(value -> value > 0)
    .mapToLong(value -> expensiveCalculation(value))
    .sum();
```

### 11.1. Conditions for Parallelism to Be Beneficial

- The source splits into relatively balanced parts.
- Each element has enough compute work to offset scheduling/combining overhead.
- Operations are order-independent or can be combined properly.
- There is no prolonged blocking I/O occupying workers.
- There is no unsafe shared mutable state.
- Downstream can consume parallel outputs or combine them efficiently.

### 11.2. Why Parallel Can Be Slower

- Small datasets where task creation and coordination overhead exceeds benefits.
- Poorly splittable sources or partition skew.
- Operations that are too lightweight.
- sorted, ordered limit, or ordered terminal operations requiring coordination.
- Contention on shared resources.
- Blocking calls occupying workers in the common ForkJoinPool.
- Collectors with expensive combiners.
- Increased garbage collection due to allocation or boxing.

### 11.3. Common ForkJoinPool and Blocking Work

Parallel streams typically use the JVM's shared ForkJoinPool. Do not assume each pipeline has its own thread pool. If a lambda performs network calls or waits on a database, workers can block and impact other work sharing the pool.

For asynchronous I/O, bounded concurrency, or dedicated executors, async APIs or reactive pipelines are generally better suited than turning a Stream into a parallel stream.

### 11.4. Parallel Does Not Mean Distributed

Parallel streams run inside a single JVM and use the process/machine's resources via the runtime. They do not automatically distribute computation across multiple hosts, nor provide network shuffling, durable checkpoints, worker recovery, or distributed state.

## 12. Side Effects and Safety in Parallel Execution

A pipeline is easy to reason about when operations mainly transform inputs into outputs without mutating external state.

### 12.1. Avoid Shared Mutable State

Dangerous example:

```java
List<Integer> results = new ArrayList<>();

values.parallelStream()
    .map(value -> value * 2)
    .forEach(results::add); // Unsafe with a shared ArrayList.
```

Multiple workers may call add concurrently. Use a terminal operation capable of collecting properly:

```java
List<Integer> results = values.parallelStream()
    .map(value -> value * 2)
    .toList();
```

### 12.2. peek Is Not Where Business Side Effects Belong

peek is useful for debugging or observing during development. Do not use it to send emails, record payments, update databases, or perform side effects that the application must reliably complete.

The pipeline may short-circuit, an operation may be optimized away in some cases, or the pipeline may not be triggered by a terminal operation.

### 12.3. Do Not Rely on Side-Effect Ordering

In a parallel stream, actions can run concurrently and in an order different from encounter order. If side effects require ordering, transactions, or retry semantics, model them explicitly using an appropriate mechanism instead of relying on forEach.

## 13. Streams Are Single-Use

A Stream pipeline is consumed by a terminal operation. Once a terminal operation is invoked, that Stream cannot be reused.

```java
Stream<String> stream = names.stream();

long count = stream.count();

// Wrong: stream has already been consumed.
List<String> copy = stream.toList();
```

If two independent computations are needed, create two Streams from a re-traversable source:

```java
long count = names.stream().count();

List<String> sorted = names.stream()
    .sorted()
    .toList();
```

Not every source can be reopened. Files, network responses, or generators may be one-shot sources or require separate resource management. If multiple passes are required, consider materializing the data or designing a source capable of safely creating new Streams.

## 14. Finite, Infinite Streams, and Short-Circuiting

Stream.generate and Stream.iterate can create infinite streams. Pipelines need an operation bounding element count or a short-circuiting terminal operation.

```java
List<Long> firstSquares = Stream.iterate(1L, n -> n + 1)
    .map(n -> n * n)
    .limit(10)
    .toList();
```

### 14.1. limit and findFirst

limit(n) caps the number of elements emitted downstream. On parallel ordered streams, guaranteeing the exact first elements may require coordination. If encounter order is unneeded, consider unordered() before certain operations after verifying semantics.

### 14.2. anyMatch and noneMatch

These terminal operations can finish early once the answer is determined. With infinite sources, short-circuiting lets the pipeline terminate if the condition is satisfied or refuted after a finite number of elements.

If the condition is never met and the source is infinite, the pipeline can run forever. Place timeouts or bounds at the orchestration layer when business rules require it.

## 15. Resource Management and Exceptions

### 15.1. Closing I/O-Backed Streams

Some Streams hold external resources, such as Files.lines. Always use try-with-resources:

```java
try (Stream<String> lines = Files.lines(Path.of("orders.csv"))) {
    long paidOrders = lines
        .filter(line -> line.contains(",PAID,"))
        .count();

    System.out.println("Paid orders=" + paidOrders);
}
```

A terminal operation does not replace closing the resource. For Streams with onClose handlers or external resources, ensure close() is called.

### 15.2. Exceptions in Lambdas

Standard Stream functional interfaces do not declare checked exceptions. If an operation calls an API throwing a checked exception, handle or convert the exception deliberately. Do not catch exceptions and return null or silently drop errors without a policy.

Runtime exceptions generally propagate out of the terminal operation. In a parallel pipeline, a failure in one branch can fail the terminal operation; do not assume other branches stopped instantaneously or that side effects rolled back.

### 15.3. Retries Are Not Built Into Streams

If an element fails, Streams do not provide durable retries, dead-lettering, offset commits, or resuming from checkpoints. You can write retry logic inside a lambda, but that retry is purely local and you must manage timeouts, idempotency, attempt counts, and final failures yourself.

## 16. Java 17 Example: Revenue Pipeline by Account

The following example models orders with multiple line items. The pipeline filters paid orders, flattens lines, computes each line's amount, and aggregates revenue by account.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class OrderRevenuePipeline {
    record Line(String sku, int quantity, BigDecimal unitPrice) {}

    record Order(
        long id,
        String accountId,
        String status,
        List<Line> lines
    ) {}

    record AccountAmount(String accountId, BigDecimal amount) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(1, "A-100", "PAID", List.of(
                new Line("BOOK", 2, new BigDecimal("12.50")),
                new Line("PEN", 3, new BigDecimal("1.20"))
            )),
            new Order(2, "B-200", "CANCELLED", List.of(
                new Line("BAG", 1, new BigDecimal("35.00"))
            )),
            new Order(3, "A-100", "PAID", List.of(
                new Line("MUG", 1, new BigDecimal("8.00"))
            )),
            new Order(4, "B-200", "PAID", List.of(
                new Line("NOTEBOOK", 4, new BigDecimal("3.50"))
            ))
        );

        Map<String, BigDecimal> revenueByAccount = orders.stream()
            .filter(order -> "PAID".equals(order.status()))
            .flatMap(order -> order.lines().stream()
                .map(line -> new AccountAmount(
                    order.accountId(),
                    line.unitPrice().multiply(
                        BigDecimal.valueOf(line.quantity())
                    )
                )))
            .collect(Collectors.groupingBy(
                AccountAmount::accountId,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    AccountAmount::amount,
                    BigDecimal::add
                )
            ));

        revenueByAccount.forEach((account, amount) ->
            System.out.println(account + " -> " + amount)
        );
    }
}
```

Save as **OrderRevenuePipeline.java**, compile with **javac OrderRevenuePipeline.java**, and run **java OrderRevenuePipeline** on JDK 17 or later.

### 16.1. Reading the Pipeline Step-by-Step

1. orders.stream() creates the source from the List.
2. filter drops orders not in PAID status.
3. flatMap expands each order into a stream of line items.
4. map constructs an AccountAmount per line, multiplying unit price by quantity.
5. groupingBy groups by account ID.
6. reducing sums amounts within each group.
7. collect triggers the pipeline and returns the Map.

### 16.2. Expected Output

- Account A-100 has revenue 36.60.
- Account B-200 has revenue 14.00.
- The CANCELLED order does not contribute to the result.

BigDecimal is used for currency to avoid binary floating-point inaccuracies of double. In real systems, define currency, scale, rounding modes, and handling for refunds/discounts/taxes.

## 17. When Are Java Streams Suitable for Dataflow?

Java Streams are helpful when data can be traversed from an in-process source and computations follow clear transformation/aggregation shapes.

Suitable for:
- Processing in-memory collections or arrays.
- Small ETL jobs or moderate batches within a single JVM.
- Cleaning, filtering, mapping, and aggregating data.
- Parallel computations over well-splittable sources.
- Writing concise, testable transformation expressions.

Consider alternative solutions when:
- Input is an infinite stream that must run continuously.
- Demand/backpressure across multiple stages is required.
- Multiple network services and async I/O are involved.
- Stateful windows, event-time, and watermarks are needed.
- Distribution across multiple hosts is required.
- Checkpointing, replay, durable retries, and recovery are needed.
- Offset management, exactly-once semantics, or durable queues are required.

## 18. Distinguishing Java Streams, CompletableFuture, and Reactive Streams

These three APIs can appear in the same application, yet solve different problems.

| Tool | Primary model | Suitable for |
|---|---|---|
| Java Stream | Transformation chain over traversed elements | In-process collections/batches |
| CompletableFuture | Asynchronous results and task dependencies | API calls, composing async results |
| Reactive Streams / Flow | Publisher–Subscriber with demand and backpressure | Asynchronous streams, controlling emitted element counts |
| Distributed dataflow engine | Operator graphs, state, partitions, and runtime coordination | Distributed, stateful, recoverable pipelines |

### 18.1. Java Streams Are Not Reactive Streams

Java Streams are typically pulled by a terminal operation through the pipeline. Reactive Streams use Publisher/Subscriber and demand, where the Subscriber requests how many elements it wants via a subscription.

parallelStream() does not create a demand protocol and does not provide cross-system backpressure. Parallelism is how computation is split, whereas backpressure is how emission/consumption rates are regulated.

### 18.2. CompletableFuture Is Not a Collection Pipeline

CompletableFuture represents a single result available in the future. Operations like thenApply, thenCompose, and thenCombine establish dependencies between async tasks. It does not inherently provide an element stream with demand or window state.

### 18.3. Deliberate Combination

An application might use a Stream to transform a small collection after receiving a result from a CompletableFuture, or use a reactive pipeline to process a continuous event stream and turn a finite batch into a Stream for local calculation.

The key is selecting abstractions by required semantics: finite or infinite data, synchronous or asynchronous, demand/backpressure or not, and where state/recovery reside.

## 19. Common Mistakes When Writing Stream Pipelines

**Forgetting the terminal operation.** Intermediate operations only describe the pipeline; without a terminal operation there is usually no traversal.

**Reusing a Stream.** A Stream consumed by a terminal operation cannot be reused.

**Placing side effects in peek.** Short-circuiting or unexecuted pipelines can prevent actions from running as expected.

**Mutating the source collection during traversal.** Modifying the source outside its contract can cause errors or undefined results.

**Using parallel for small tasks.** Scheduling and combining overhead can outweigh benefits.

**Using shared mutable state inside forEach.** Can create race conditions when running in parallel.

**Using reduce with non-associative combiners.** Results can change depending on how the runtime groups elements.

**Using sorted or distinct on huge datasets without accounting for memory.** Stateful stages may need to buffer many elements.

**Assuming order in parallel forEach.** Use forEachOrdered when order is required, or drop ordering when semantics allow.

**Calling blocking I/O in the common ForkJoinPool.** Workers can get tied up and affect other pipelines.

**Not closing Files.lines.** Resources such as file descriptors can remain open longer than needed.

**Using Streams for jobs needing durable checkpoints/retries.** The Stream API does not track offsets, state, or progress on its own.

## 20. Workflow for Designing and Optimizing a Stream Pipeline

### Step 1 — Identify Source and Size

Is the source a Collection, array, file, generator, or I/O? Is data finite or infinite? Is it re-traversable? Does the source have encounter order and a good Spliterator?

### Step 2 — Specify Semantics Explicitly

Define filtering, mapping, grouping, ordering, duplicates, nulls, exceptions, and side effects. Every operation needs a business justification.

### Step 3 — Place Filters and Projections Sensibly

Drop records early if filtering is safe and selective. Only construct objects/fields actually needed. Do not reorder transformations unless semantics are equivalent.

### Step 4 — Identify Stateful Stages

Flag distinct, sorted, limit, skip, and stateful operations. Estimate memory and latency when sources are large.

### Step 5 — Choose collect vs. reduce

Use reduce for associative combining operations. Use Collectors for Lists, Maps, grouping, partitioning, or mutable containers.

### Step 6 — Determine Ordering Requirements

Only preserve encounter order when business rules require it. unordered() can help parallel operations, provided you verify order does not affect output.

### Step 7 — Measure Sequential First

Measure throughput, allocation, GC, and latency with representative data. Never assume parallel is faster by default.

### Step 8 — Experiment with Parallel in a Controlled Way

Compare stream() and parallelStream() under identical inputs, warm-up, and environments. Measure CPU, wall-clock time, contention, tail latency, and memory.

### Step 9 — Verify Correctness and Failures

Compare outputs, duplicates, exceptions, side effects, and resource closure. If the job needs resume/replay, design checkpoints or durable sources at another layer.

### Step 10 — Document Limitations

Record input size, JDK version, source type, parallelism, memory, and measurements. A benchmark on an in-memory ArrayList does not represent a File, network source, or distributed stream.

## 21. Production Readiness Checklist for Stream Pipelines

1. **Source:** where does data come from, is it finite or infinite, is it re-traversable?
2. **Lifecycle:** who owns and closes the Stream/resources?
3. **Laziness:** which terminal operation triggers the pipeline?
4. **Transformations:** do map/filter/flatMap preserve exact semantics?
5. **Stateful stages:** do distinct/sorted/limit require large memory?
6. **Ordering:** is encounter order a business requirement?
7. **Reduction:** is the combiner associative and is the identity correct?
8. **Collector:** does it use parallel-safe containers?
9. **Side effects:** do lambdas mutate shared state or call external services?
10. **Parallelism:** does the source split well and is the workload heavy enough?
11. **Blocking:** is any I/O blocking workers in the common pool?
12. **Exceptions:** how are errors propagated, classified, and handled?
13. **Resources:** are file/network resources closed?
14. **Scale:** are memory, allocation, and GC appropriate for input sizes?
15. **Recovery:** are offsets, checkpoints, retries, or durable replay needed?
16. **Backpressure:** can upstream be throttled based on demand?
17. **Measurement:** have sequential/parallel been benchmarked with representative workloads?

Java Streams express a chain of data transformations as a clear pipeline: the source provides elements, intermediate operations describe processing steps, and the terminal operation triggers traversal. Lazy evaluation avoids intermediate collections and supports short-circuiting; Spliterator provides traversal/splitting mechanics; Collectors and reductions produce results. Parallel streams can accelerate independent computations over well-splittable sources, yet still run inside a single JVM and require attention to ordering, side effects, stateful operations, and blocking. When a problem requires infinite streams, demand/backpressure, async coordination, checkpoints, or distributed recovery, move to abstractions/runtimes with those semantics instead of expecting Java Streams to provide them automatically.

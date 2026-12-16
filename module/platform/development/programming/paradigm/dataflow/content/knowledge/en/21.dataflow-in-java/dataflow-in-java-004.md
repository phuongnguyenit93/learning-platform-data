# Laziness, Intermediate Operators, and Terminal Operations

> **Key idea:** A Java Stream describes a data processing pipeline declaratively. The source supplies elements, intermediate operations describe transformation steps, and a terminal operation starts data traversal to produce a result or side effect. Laziness allows the runtime to fuse steps, avoid creating intermediate collections, and stop early once sufficient results are found. To use it properly, you must understand when a pipeline executes, which operators retain state, which terminals can short-circuit, and which behaviors are not guaranteed.

This lesson belongs to the **Dataflow in Java** chapter of the **DATAFLOW_PROGRAMMING** module. Its content connects the Stream API with the dataflow model: sources, operators, dependencies, traversal, scheduling, stream merging, and parallel processing. The focus is on understanding lazy evaluation, classifying intermediate operations, choosing terminal operations, managing stream lifecycles, and avoiding bugs from reusing streams or misusing side effects.

## 1. Java Streams Express a Data Pipeline

A Stream pipeline typically has three parts:

1. **Source:** where data is supplied from, e.g., a collection, array, file, generator, or another stream.
2. **Intermediate operations:** transformation steps such as **filter**, **map**, **flatMap**, **sorted**, and **distinct**.
3. **Terminal operation:** an operation that consumes the pipeline, such as **toList**, **collect**, **reduce**, **count**, **forEach**, or **findFirst**.

~~~mermaid
flowchart LR
    S["Source<br/>List<Order>"] --> F["filter(PAID)"]
    F --> M["map(toSummary)"]
    M --> T["toList()"]
    T --> R["List<Summary>"]
~~~

A Stream is not a new collection containing all transformed data. It describes how elements will be processed when the pipeline is consumed.

Example:

~~~java
List<String> names = orders.stream()
    .filter(order -> order.totalCents() > 100_000)
    .map(Order::customerName)
    .map(String::trim)
    .toList();
~~~

The pipeline can be read as a chain of edges in a dataflow:

- The source emits each Order.
- Filter lets only orders above the threshold proceed.
- Map transforms Order into the customer name.
- The next map normalizes the string.
- toList consumes the results and builds the final list.

Intermediate steps do not run immediately when declared. The terminal operation triggers traversal.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish sources, intermediate operations, and terminal operations.
2. Explain lazy evaluation and when a pipeline actually executes.
3. Classify stateless and stateful intermediate operations.
4. Use short-circuit operations with finite or infinite streams.
5. Choose appropriate terminal operations for collect, reduce, match, and search.
6. Avoid unsafe side effects, stream reuse, and resource leaks.
7. Understand the differences between sequential and parallel streams.

## 2. Lazy Evaluation

When an intermediate operation is called, the Stream constructs the next pipeline stage but generally does not traverse the source yet.

~~~java
Stream<String> pipeline = names.stream()
    .filter(name -> {
        System.out.println("filter: " + name);
        return name.startsWith("A");
    })
    .map(name -> {
        System.out.println("map: " + name);
        return name.toUpperCase();
    });

System.out.println("Pipeline created");
~~~

The code above only constructs the pipeline. The messages inside the lambdas do not appear yet because there is no terminal operation.

When calling:

~~~java
List<String> result = pipeline.toList();
~~~

Only then does the Stream begin pulling elements from the source, running filter and map, and passing results to the terminal operation.

### 2.1. Why Lazy Evaluation Is Useful

- Avoids computing elements in advance that might not be needed.
- Can stop early once a result is found.
- Lets the runtime fuse multiple transformations into a single pass.
- Avoids allocating intermediate collections after each operator.
- Reduces memory usage and allocations in many pipelines.

Lazy does not mean every operator processes each record independently as soon as it arrives. Some operators must inspect multiple elements or retain state before emitting output, such as sorted.

### 2.2. Intermediate Operations Are Not Terminal Operations

Calls like filter, map, peek, and sorted return a new Stream. They do not return a processed list.

Conversely, toList, collect, count, and forEach consume the stream. After a terminal operation, that stream can no longer be used.

## 3. Execution Time and Lambda Invocation Order

With the pipeline:

~~~java
List<Integer> result = numbers.stream()
    .filter(n -> {
        System.out.println("filter " + n);
        return n % 2 == 0;
    })
    .map(n -> {
        System.out.println("map " + n);
        return n * 10;
    })
    .toList();
~~~

In a sequential stream, each element usually passes through filter and then map if retained. For instance, odd elements are dropped by filter and never reach map.

This differs from thinking filter runs across the entire collection, builds a new collection, and then map runs over that collection. Stream implementations can typically fuse steps into a single traversal.

However, do not rely on lambda invocation order to perform secondary business logic. The API permits optimizations and does not guarantee that every behavioral parameter will be invoked if the terminal result does not need them.

## 4. Intermediate Operations: Stateless vs. Stateful

Intermediate operations can be divided into two groups useful for performance analysis.

| Group | Characteristics | Examples |
| --- | --- | --- |
| **Stateless** | Result for an element requires no information about prior elements | filter, map, flatMap, peek |
| **Stateful** | Requires remembering or coordinating information across multiple elements | distinct, sorted, limit, skip |

This classification describes processing requirements; it does not mean a stateful operation always buffers the entire source in every implementation. Exact costs depend on the operator, source, and sequential/parallel mode.

### 4.1. Stateless Operations

filter checks each element independently. map transforms each element independently. flatMap maps one element to a sub-stream and merges those sub-elements into the common stream.

~~~java
List<String> tags = orders.stream()
    .filter(Order::isPaid)
    .map(Order::tags)
    .flatMap(List::stream)
    .distinct()
    .toList();
~~~

In the example, filter and map need not remember previous records. flatMap expands one order into multiple tags. distinct must track previously seen tags to deduplicate, so it is stateful.

### 4.2. Stateful Operations

- distinct needs to know which values have appeared.
- sorted needs to order elements using a comparator.
- limit(n) and skip(n) must track position or count of consumed elements.
- takeWhile and dropWhile depend on element position in encounter order when the stream is ordered.

Stateful operations may require buffering or coordination, especially in parallel streams. Placing them early in a pipeline can be expensive; placing them later can reduce the number of elements stored. Placement decisions must consider semantics and actual record counts.

## 5. Filter and Map: Per-Element Transformations

filter(predicate) keeps elements satisfying a condition.

~~~java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
~~~

map(function) transforms each element into another element.

~~~java
List<Long> totals = orders.stream()
    .map(Order::totalCents)
    .toList();
~~~

The two operators can be chained to pass only necessary data to subsequent steps:

~~~java
long paidRevenue = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToLong(Order::totalCents)
    .sum();
~~~

mapToLong converts to the primitive stream LongStream, avoiding boxing each value into a Long in many cases.

### 5.1. Primitive Streams

Java provides IntStream, LongStream, and DoubleStream with operators tailored for integers and floating-point numbers.

Example:

~~~java
long totalBytes = files.stream()
    .mapToLong(FileInfo::sizeBytes)
    .sum();
~~~

Primitive streams are useful when a pipeline processes many numeric values. Converting between object streams and primitive streams uses mapToInt, mapToLong, mapToDouble, boxed, or mapToObj.

## 6. FlatMap: One Input Producing Many Outputs

map usually maps one element to one value. flatMap maps one element to a sub-stream and flattens those sub-streams.

For example, each order contains multiple order lines:

~~~java
List<OrderLine> lines = orders.stream()
    .flatMap(order -> order.lines().stream())
    .toList();
~~~

Logic diagram:

~~~mermaid
flowchart TD
    O["Order A"] --> A["Lines A1, A2"]
    P["Order B"] --> B["Lines B1, B2, B3"]
    A --> F["flatMap"]
    B --> F
    F --> R["A1, A2, B1, B2, B3"]
~~~

flatMap changes the grain from order to order-line. This matters when counting or summing: counting after flatMap counts order lines, no longer orders.

Whenever an input needs to produce zero or more outputs, flatMap is preferable to building nested lists and flattening them manually.

## 7. Short-Circuit Intermediate Operations

Some intermediate operations can limit the amount of data consumed:

- limit(n) allows at most n elements to pass downstream.
- takeWhile(predicate) retains the leading prefix in encounter order up to the first element failing the predicate.
- dropWhile(predicate) discards the leading prefix in encounter order while the predicate holds, then passes the remainder.

Example:

~~~java
List<Integer> firstFiveEven = numbers.stream()
    .filter(n -> n % 2 == 0)
    .limit(5)
    .toList();
~~~

If the source has encounter order and only the first 5 even numbers are needed, the pipeline can stop reading the source once 5 results are found.

limit and takeWhile can substantially change cost because the entire source need not be processed. With parallel ordered streams, identifying the exact first elements in encounter order may require coordination and be less efficient than a sequential stream.

### 7.1. takeWhile vs. filter

filter(p) keeps every element satisfying p, even if non-matching elements appeared earlier.

takeWhile(p) keeps only the contiguous leading prefix satisfying p. Upon encountering the first failing element, the rest are not emitted in encounter order.

~~~java
List<Integer> filtered = numbers.stream()
    .filter(n -> n < 5)
    .toList();

List<Integer> prefix = numbers.stream()
    .takeWhile(n -> n < 5)
    .toList();
~~~

If the input is [1, 2, 7, 3, 4], filter returns [1, 2, 3, 4], while takeWhile returns [1, 2].

## 8. Short-Circuit Terminal Operations

Some terminal operations can stop once the answer is determined:

| Operation | When it can stop |
| --- | --- |
| anyMatch(p) | When one matching element is found |
| allMatch(p) | When one non-matching element is found |
| noneMatch(p) | When one matching element is found |
| findFirst() | When the first element in encounter order is determined |
| findAny() | When any element is found |
| min / max | Usually must traverse all elements to find the extremum |
| count() | Usually needs element count, though implementations may optimize if source size is known |

Example:

~~~java
boolean hasOverdue = invoices.stream()
    .anyMatch(Invoice::isOverdue);
~~~

If the first invoice is already overdue, there is no need to check all remaining invoices.

findFirst honors the first element in encounter order. findAny allows selecting any element and is often more favorable for parallel streams when no specific ordering is required.

### 8.1. Infinite Streams

Stream.iterate and Stream.generate can produce infinite streams. They need a bounding operation or a short-circuiting terminal operation to terminate.

~~~java
List<Long> firstTenSquares = Stream.iterate(1L, n -> n + 1)
    .map(n -> n * n)
    .limit(10)
    .toList();
~~~

Calling toList directly on an infinite stream without a bound prevents the pipeline from completing.

Some terminals like anyMatch can finish on an infinite stream if the predicate finds a match. If a match is never found, the operation can run forever.

## 9. Terminal Operations: Consuming the Pipeline

The terminal operation triggers traversal and defines how results are produced.

| Category | Operations | Result |
| --- | --- | --- |
| Materialize | toList, toArray | Collection or array |
| Aggregate | count, min, max, sum, average, summaryStatistics | Aggregated value |
| Reduce | reduce | Combines elements into a single result |
| Collect | collect | Builds a container or result structure |
| Search/match | findFirst, findAny, anyMatch, allMatch, noneMatch | Search/boolean result |
| Side-effect terminal | forEach, forEachOrdered | Executes an action per element |

After a terminal operation completes, the stream is consumed. You cannot call a second terminal operation on the same stream object.

## 10. collect: Gathering Results into a Container

collect is commonly used to build lists, sets, maps, or aggregate structures.

~~~java
Map<Status, List<Order>> byStatus = orders.stream()
    .collect(Collectors.groupingBy(Order::status));
~~~

Common collectors:

~~~java
List<String> names = orders.stream()
    .map(Order::customerName)
    .toList();

Set<String> regions = orders.stream()
    .map(Order::region)
    .collect(Collectors.toSet());

Map<String, Long> revenueByStore = orders.stream()
    .collect(Collectors.groupingBy(
        Order::storeId,
        Collectors.summingLong(Order::totalCents)
    ));
~~~

Collectors specify how to create containers, add elements, and combine partial containers. This is particularly important for parallel streams.

### 10.1. toList and Collectors.toList

Stream.toList() returns a list that cannot be structurally modified via mutating List methods. Collectors.toList() makes no guarantee on the exact List type or mutability.

If a mutable list is needed, request it explicitly:

~~~java
List<Order> mutable = orders.stream()
    .filter(Order::isPaid)
    .collect(Collectors.toCollection(ArrayList::new));
~~~

## 11. reduce: Combining Elements into a Single Value

reduce fits combining operations with clear combination rules.

~~~java
long revenue = orders.stream()
    .mapToLong(Order::totalCents)
    .sum();
~~~

For object streams, you can use:

~~~java
Optional<Long> total = amounts.stream()
    .reduce(Long::sum);
~~~

Or provide an identity:

~~~java
long total = amounts.stream()
    .reduce(0L, Long::sum);
~~~

### 11.1. Associativity and Parallel Reduction

For reduce to work correctly when splitting data into multiple parts, the combining operation must be associative according to the data type's semantics:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Integer addition without overflow is a simple example. Numeric subtraction is not associative:

\[
(10 - 3) - 2 \ne 10 - (3 - 2)
\]

Do not use non-associative reductions when a stream may run in parallel.

For floating-point numbers, changing addition order can create rounding differences. If exact financial results are required, choose suitable data types and rounding rules rather than relying on double.

### 11.2. Three-Argument Reduce

The reduce(identity, accumulator, combiner) form lets you define how elements accumulate and how partial results combine.

The accumulator and combiner must be compatible; the identity must truly be a neutral element. If this contract is violated, parallel results can be wrong even when sequential runs appear right.

## 12. Why Should You Not Use a Mutable Container with reduce?

A common mistake is using reduce to mutate a single ArrayList:

~~~java
List<String> names = stream.reduce(
    new ArrayList<>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

This violates reduce's expectation that combining does not corrupt the identity/partial results; in parallel mode it can cause incorrect behavior.

Use collect for mutable reductions:

~~~java
List<String> names = stream.collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
~~~

Collectors are designed to manage separate accumulation containers and combine them according to contract.

## 13. forEach, forEachOrdered, and Side Effects

forEach performs an action on each element. With parallel streams, action invocation order is not guaranteed.

~~~java
orders.parallelStream()
    .forEach(order -> System.out.println(order.id()));
~~~

If output side effects must preserve encounter order, use forEachOrdered:

~~~java
orders.parallelStream()
    .forEachOrdered(order -> writeLine(order.id()));
~~~

forEachOrdered can reduce parallelism because it must preserve observable ordering.

Do not use shared mutable collections or unsynchronized counters inside parallel stream lambdas. Instead, use collect, reduce, or concurrent structures with appropriate contracts.

### 13.1. Why peek Is Not a Business Hook

peek is often helpful for observing a pipeline while debugging:

~~~java
List<String> result = names.stream()
    .peek(name -> logger.debug("input={}", name))
    .filter(this::isAllowed)
    .toList();
~~~

Do not use peek to send messages, write to a database, or increment business metrics. Pipelines can be optimized and behavioral parameters are not guaranteed to execute if they do not affect the terminal result. For example, count can obtain size directly from a known-size source without executing map/peek.

Important side effects should be an explicit step with proper failure handling, idempotency, and transactions.

## 14. Streams Are Single-Use

A Stream object cannot be consumed multiple times.

~~~java
Stream<String> stream = names.stream();

long count = stream.count();
// Calling stream.toList() now throws IllegalStateException.
~~~

If multiple independent computations are needed, create a new stream from the source or use a Supplier:

~~~java
Supplier<Stream<String>> streamFactory = names::stream;

long count = streamFactory.get().count();
List<String> sorted = streamFactory.get().sorted().toList();
~~~

Do not store a Stream in a field for long-term reuse. A Stream describes a single processing pass, not a data container.

## 15. Streams and Resource Lifecycle

Some sources manage external resources such as files or channels.

For example, Files.lines opens a file and returns a Stream. The stream must be closed to release the file handle:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
~~~

A terminal operation does not replace the responsibility to close resources. For streams managing resources, use try-with-resources.

onClose can register a callback when the stream is closed, but should not be treated as a terminal operation or an automatic closing mechanism for every stream.

## 16. Encounter Order and Unordered Streams

Some sources have encounter order, such as a List. Some sources guarantee no ordering, such as a HashSet.

sorted, findFirst, limit, takeWhile, and forEachOrdered can depend on encounter order.

If order is meaningless, calling unordered can give the runtime more optimization freedom in some pipelines:

~~~java
long count = events.parallelStream()
    .unordered()
    .filter(Event::isValid)
    .distinct()
    .count();
~~~

Only drop ordering when downstream does not need order. unordered does not shuffle data into a specific order; it removes the encounter-order constraint from the pipeline.

## 17. Parallel Streams: Splitting Sources for Concurrent Processing

parallelStream or parallel allows a pipeline to process concurrently when the source and operators support it.

~~~java
long total = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalCents)
    .sum();
~~~

The runtime can split the source into smaller chunks via Spliterator, process chunks across multiple workers, and combine results.

### 17.1. When Is Parallelism Beneficial?

- The source is large enough to offset scheduling overhead.
- Per-element work is sufficiently CPU-intensive.
- The source can be split relatively evenly.
- Operators and collectors support parallel semantics.
- There is no shared I/O bottleneck or heavy lock contention.

### 17.2. When Can Parallel Be Slower?

- Small datasets.
- Very lightweight lambdas.
- Sources that split poorly.
- Stateful operations requiring coordination.
- Pipelines requiring strict ordering.
- Shared mutable state or synchronized blocks.
- Work mostly waiting on I/O without proper concurrency bounds.

A parallel stream is not distributed execution. It runs inside one JVM and typically uses the shared ForkJoinPool. It does not distribute tasks to other machines, nor automatically provide checkpoints or exactly-once delivery.

## 18. Designing Side-Effect-Free Pipelines

A good pipeline transforms data using pure functions and only performs side effects at explicit boundaries.

~~~java
List<Receipt> receipts = orders.stream()
    .filter(Order::isPaid)
    .map(this::toReceipt)
    .toList();

receiptRepository.saveAll(receipts);
~~~

This is easier to test than calling the repository inside map or filter. It also separates:
- Data selection and transformation rules.
- I/O tasks.
- Retries and idempotency.
- Transaction boundaries.
- Observability and logging.

If large datasets cannot be materialized into a full list, process in batches or use a specialized streaming API. Do not assume toList fits every source size.

## 19. Comprehensive Example: Store Revenue Pipeline

Suppose we have payment records. The goal is to aggregate transaction counts and revenue by store.

~~~java
record Payment(
    String paymentId,
    String storeId,
    boolean captured,
    long amountCents
) {}

record StoreRevenue(long paymentCount, long amountCents) {}

Map<String, StoreRevenue> revenueByStore =
    payments.stream()
        .filter(Payment::captured)
        .collect(Collectors.groupingBy(
            Payment::storeId,
            Collector.of(
                () -> new long[2],
                (state, payment) -> {
                    state[0]++;
                    state[1] = Math.addExact(
                        state[1],
                        payment.amountCents()
                    );
                },
                (left, right) -> {
                    left[0] = Math.addExact(left[0], right[0]);
                    left[1] = Math.addExact(left[1], right[1]);
                    return left;
                },
                state -> new StoreRevenue(state[0], state[1])
            )
        ));
~~~

Pipeline:
1. Filter removes uncaptured payments.
2. Group by storeId.
3. Collector accumulates count and amount.
4. Combiner merges partial states if the stream runs in parallel.
5. Finisher converts internal state into StoreRevenue.

This example illustrates the collector contract. The `long[]` array is a private mutable accumulator created by the supplier; no global array is shared across tasks. In production, use a dedicated accumulator type instead of an array so field names and invariants are explicit.

### 19.1. Choosing Built-in Simple Collectors When Available

It can be written more clearly with downstream collectors:

~~~java
Map<String, LongSummaryStatistics> stats =
    payments.stream()
        .filter(Payment::captured)
        .collect(Collectors.groupingBy(
            Payment::storeId,
            Collectors.summarizingLong(Payment::amountCents)
        ));
~~~

LongSummaryStatistics provides count, sum, min, max, and average. Choosing built-in collectors is usually more readable and less error-prone than custom mutable reductions.

## 20. Common Mistakes When Using Streams

### 20.1. Expecting Intermediate Operations to Run on Their Own

Calling filter or map without a terminal operation does not traverse the source. Check whether the pipeline has a terminal operation.

### 20.2. Reusing a Stream

After a terminal operation, the stream is consumed. Create a new stream from the source or a Supplier if multiple traversals are required.

### 20.3. Using peek for Business Logic

peek serves observation/debugging. Important side effects belong in steps with explicit semantics and failure handling.

### 20.4. Using reduce to Mutate Collections

Use collect for mutable reductions. reduce requires a combining operation that obeys identity and associativity.

### 20.5. Assuming Parallel Preserves Order

forEach does not guarantee encounter order in parallel streams. Use forEachOrdered if order is genuinely needed.

### 20.6. Using Infinite Streams Unbounded

Add limit or a short-circuit terminal capable of terminating. Otherwise, the pipeline can run indefinitely.

### 20.7. Forgetting to Close Resource-Backed Streams

Use try-with-resources for Files.lines and streams managing resources.

### 20.8. Using Parallel to Replace Backpressure

Parallel streams do not provide a demand protocol like Reactive Streams. They do not automatically throttle producers to consumer speed in a continuous asynchronous pipeline.

## 21. Workflow for Designing and Checking a Stream Pipeline

1. **Choose the source:** collection, array, file, generator, or other source.
2. **Determine grain:** does each element represent an event, entity, or aggregate?
3. **Write pure transformations:** filter, map, flatMap, and projections.
4. **Identify stateful operators:** sorted, distinct, limit, or skip.
5. **Select terminal operation:** collect, reduce, match, search, or side effect.
6. **Check short-circuiting:** can full source traversal be avoided?
7. **Check ordering:** do the source and downstream require encounter order?
8. **Check lifecycle:** can the stream be reused, are there resources to close?
9. **Evaluate parallelism:** does the source split well, is the merge associative?
10. **Measure performance:** allocation, throughput, latency, and memory on representative data.

A good pipeline both clearly expresses processing intent and has easily verifiable semantics. Do not optimize parallelism or fusion before confirming the right grain, ordering, and terminal result.

## 22. Practice Exercise: Reading Logs and Aggregating Transactions

A log file has millions of lines. Each line may be:
- INFO: normal information.
- WARN: warning.
- ERROR: error.
- Some lines not conforming to the schema.

Requirements:
1. Read the file as a stream so the entire file is not loaded into memory.
2. Count the number of ERROR lines.
3. Find the first ERROR line in file order.
4. Take up to the first 20 WARN lines.
5. Count valid records per service.
6. Ensure the file is closed even if a terminal operation throws an exception.

Answer:
- Which source and terminal operations suit each requirement?
- When can the pipeline short-circuit?
- Can a parallel stream be used if the first line in file order is required?
- How do you avoid re-parsing the file multiple times if multiple reports are needed?
- If multiple traversals are needed, should you create new streams or materialize data?
- Why shouldn't peek be used to record business metrics?

<details>
<summary>Suggested Solution</summary>

Use Files.lines(path) inside try-with-resources. Count ERROR with filter(...).count(). Find the first line with filter(...).findFirst(). Take the first 20 WARN lines with filter(...).limit(20).toList(). Each terminal operation consumes a stream, so if multiple independent reports are required, open the file and create a new stream per pass, or design a single traversal updating accumulators/reports if re-reading is too costly.

findFirst must preserve encounter order. Parallel streams can still find the right first element, but incur coordination costs; sequential is usually more predictable for sequential files. Close the stream via try-with-resources. Business metrics should be updated through collectors/accumulators or controlled side-effect steps, not via peek.

</details>

### Self-Check Questions

1. **When does a Stream pipeline start running?** When a terminal operation triggers traversal.
2. **Which group do filter and map belong to?** Typically stateless intermediate operations.
3. **Why does sorted require state?** It must coordinate multiple elements to determine ordering.
4. **How does takeWhile differ from filter?** takeWhile retains only the contiguous leading prefix matching the predicate.
5. **What is the difference between findFirst and findAny?** findFirst honors encounter order; findAny allows any matching result.
6. **When should collect be used instead of reduce?** When a mutable container or a collector with supplier/accumulator/combiner is needed.
7. **Can a Stream be reused after a terminal operation?** No; each stream can only be consumed once.
8. **Is a parallel stream a distributed stream?** No; it runs concurrently within one JVM.
9. **Why not use peek for important side effects?** Execution of behavioral parameters is not always guaranteed if they do not affect the terminal result.

## 23. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Stream source** | Source supplying elements |
| **Pipeline** | Chain of source, intermediate operations, and terminal operation |
| **Lazy evaluation** | Deferring traversal until results are needed |
| **Intermediate operation** | Transformation returning a new Stream |
| **Terminal operation** | Operation consuming the stream and producing a result/side effect |
| **Stateless operation** | Operator processing each element without state across elements |
| **Stateful operation** | Operator needing coordination or state across multiple elements |
| **Short-circuit** | Stopping processing once enough information is found to determine the result |
| **Encounter order** | Element order defined by the source/pipeline |
| **Reduction** | Combining multiple elements into a single result |
| **Collector** | Contract for creating, accumulating, combining, and finishing results |
| **Primitive stream** | Stream specialized for int, long, or double |
| **Parallel stream** | Stream dividing work within the same JVM |
| **Resource lifecycle** | Open/close lifecycle of resources managed by the source |

## 24. Conclusion

Java Streams separate pipeline description from execution time. Sources provide data, intermediate operations describe filtering and transformation, and terminal operations trigger traversal and determine results. Lazy evaluation enables early stopping and step fusion, while stateless/stateful classification helps predict buffering and coordination costs.

Choose terminal operations matching your goal, use collect for mutable reductions, ensure reduce operations satisfy identity/associativity, manage stream/resource lifecycles, and enable parallelism only when both the source and operations are suitable. Understanding these rules turns the Stream API into a clear, readable, and optimizable way to express dataflow while preserving semantics.

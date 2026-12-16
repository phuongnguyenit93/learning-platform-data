# Sequential vs. Parallel Execution and Result Equivalence Conditions

Java Streams allow describing a data processing pipeline using operations such as `filter`, `map`, `flatMap`, `sorted`, `reduce`, and `collect`. The same pipeline can execute sequentially or in parallel. Switching from `stream()` to `parallelStream()` often requires only changing how the Stream is created, yet this does not mean every program will automatically produce the same result, the same order, or the same side effects.

To use parallelism correctly, you must understand what **result equivalence** means, which transformations can run independently, which combination operations can be re-associated, and which side effects make execution order significant. The engine can split data into partitions, process them across multiple threads, and combine results. That approach is only safe when pipeline operations obey Stream contracts and the problem permits such splitting/combining.

## 1. Streams Describe Transformations, Not Just Collection Iteration

### Sequential Pipeline

Example computing the total value of paid orders:

```java
int total = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToInt(Order::amountInCents)
    .sum();
```

The pipeline describes three intents: retain paid orders, map each order to its amount in cents, and compute the sum. We do not have to write explicit loops, accumulator variables, and control branches. With `stream()`, elements are processed sequentially.

Intermediate operations like `filter` and `mapToInt` are typically lazy: they do not traverse data until a terminal operation such as `sum`, `toList`, `count`, or `forEach` is invoked. Thus, a pipeline is a job specification the library can execute when results are needed.

### Parallel Pipeline

The same transformation can be requested to run in parallel:

```java
int total = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .mapToInt(Order::amountInCents)
    .sum();
```

Or switch an already-created Stream to parallel mode:

```java
int total = orders.stream()
    .parallel()
    .filter(order -> order.status() == Status.PAID)
    .mapToInt(Order::amountInCents)
    .sum();
```

In this case, the library can partition the source data, process each partition across workers, and merge partial sums. The statement still describes the exact same filtering, mapping, and aggregation. However, the concrete schedule, which thread handles each partition, and completion order can vary across runs.

### Sequential and Parallel Are Two Execution Modes

| Aspect | Sequential | Parallel |
|---|---|---|
| Element processing | Typically one thread processes elements through the pipeline | Can split elements into partitions for concurrent processing |
| Completion order | Typically follows encounter order for ordered operations | Partitions can complete out of encounter order |
| Splitting and merging | Minimal coordination overhead | Incurs source splitting, scheduling, and merging overhead |
| Side effects | Can still break if operations interfere or depend on state | Higher risk of race conditions and ordering dependencies |
| Performance | Often suits small datasets or cheap operations | Can perform well with large datasets and independent work |

Parallel mode is an execution choice. It does not inherently make a pipeline more correct or faster.

## 2. What Does Result Equivalence Mean?

Before comparing the two modes, define which aspects of the result must match. At least four dimensions can be examined:

1. **Values:** are the resulting values identical?
2. **Multiplicity:** does the output preserve the same counts of duplicate elements?
3. **Ordering:** if business logic requires order, does the output preserve that exact order?
4. **Observable effects:** are external state, exceptions, or emitted messages compliant with the contract?

Two pipelines might be equivalent as a set of values yet differ in order. They might return the same sum yet emit logs in different orders. Or they might build the same list under normal conditions yet fail in parallel because both threads mutate a shared `ArrayList`.

Therefore, "result equivalence" does not necessarily mean every execution detail is identical. It means the observations promised by the program's contract remain intact. If order is not part of the contract, changing order may be acceptable. If sending notifications, updating accounts, or writing data is part of the contract, you must ensure side effects are neither duplicated nor unexpectedly reordered.

### Encounter Order

Encounter order is the order in which a Stream receives elements from its source, if the source is ordered. For example, `List` has element position order; `HashSet` guarantees no stable iteration order. A Stream may carry the `ORDERED` characteristic or not, depending on its source and operations.

On a Stream with encounter order, many intermediate and terminal operations are defined to respect that order. Still, not every operation preserves order, and some operations can execute in parallel while still producing the final result in encounter order.

Example:

```java
List<String> names = List.of("An", "Bình", "Chi", "Dũng");

List<String> result = names.parallelStream()
    .map(name -> name.toUpperCase(Locale.ROOT))
    .toList();
```

`toList()` on a Stream with encounter order preserves the encounter order of elements in the list. Mapping work may run in parallel, yet the output list remains ordered according to the source.

Conversely:

```java
names.parallelStream()
    .map(name -> name.toUpperCase(Locale.ROOT))
    .forEach(System.out::println);
```

`forEach` does not guarantee actions are invoked in encounter order under parallel execution. If actions must happen in encounter order, use `forEachOrdered`, though preserving order can reduce parallel execution and affect performance.

### findFirst and findAny

`findFirst()` requires the first element in encounter order if the Stream is ordered. `findAny()` allows returning any element and is particularly useful in parallel processing when selecting the first element is unnecessary.

```java
Optional<Order> firstPaid = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .findFirst();

Optional<Order> anyPaid = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .findAny();
```

Both expressions might return the same order in a single run, but `findAny()` makes no commitment to pick the first order. If business logic requires "the earliest paid order chronologically", sort or select using the timestamp key and an appropriate secondary tie-breaker; do not use `findAny()`.

### Dropping Order Constraints When Truly Unneeded

`unordered()` lets the Stream drop the encounter-order requirement for subsequent stages. This can allow parallel operations such as `distinct`, `limit`, or set processing to execute more efficiently, but only use it when ordering carries no business meaning.

```java
Set<String> uniqueRegions = orders.parallelStream()
    .unordered()
    .map(Order::region)
    .collect(Collectors.toSet());
```

The result is a set of unique regions; order is not required. If the output is a list used for UI display or pagination, preserve or establish ordering explicitly.

## 3. Crucial Conditions: Non-Interfering and Stateless Functions

Java Streams generally require behavioral parameters such as predicates, mappers, and accumulators to be **non-interfering** and **stateless**.

- **Non-interfering:** the operation does not modify the data source being processed by the Stream while the pipeline runs.
- **Stateless:** the operation's outcome does not depend on mutable state from earlier calls or uncontrolled shared state.

These conditions let the engine split work and alter execution schedules without altering transformation semantics.

### Do Not Mutate the Source Collection in the Pipeline

Example to avoid:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

names.stream()
    .filter(name -> {
        names.remove(name); // mutating source during traversal
        return true;
    })
    .toList();
```

Mutating the source collection while the Stream processes it violates non-interference and can trigger `ConcurrentModificationException` or undefined behavior under the operation's contract. Produce a new result and update the source in a separate step if truly required.

### Do Not Use Shared Variables as Accumulators

Dangerous example:

```java
List<Integer> results = new ArrayList<>();

numbers.parallelStream()
    .filter(this::isValid)
    .forEach(results::add); // multiple threads writing to ArrayList concurrently
```

`ArrayList` is unsafe when mutated concurrently by multiple threads. Elements can be lost, internal structure corrupted, or exceptions thrown. The declarative approach is letting the Stream collect the results:

```java
List<Integer> results = numbers.parallelStream()
    .filter(this::isValid)
    .toList();
```

Or:

```java
List<Integer> results = numbers.parallelStream()
    .filter(this::isValid)
    .collect(Collectors.toList());
```

Collectors manage local accumulation buffers and merge them per contract. With `Stream.toList()` (Java 16 and later), the returned list is unmodifiable; `Collectors.toList()` does not guarantee a concrete list class or mutability in the API contract.

### Side Effects in map/filter/peek Cause Unpredictability

Do not use transformation operations to execute side effects:

```java
AtomicInteger counter = new AtomicInteger();

long count = orders.parallelStream()
    .map(order -> {
        counter.incrementAndGet();
        return order;
    })
    .count();
```

`AtomicInteger` protects increments from race conditions, yet does not make side effects a reliable part of pipeline semantics. Here, `map` does not alter element count; if the source has a known size and the terminal operation only needs `count`, the engine can compute the count without calling the mapper. Consequently, the counter might not increment as expected. This is why behavioral parameters must not be used for auditing or state updates.

`peek` is mainly useful for observing/debugging pipelines during development; do not rely on it for audit logging, sending notifications, or updating business state. When side effects are needed, place them at an explicit boundary after results are determined and design separate error handling, retries, and idempotency.

## 4. Reduction: Mathematical Conditions for Splitting and Merging Results

One of the most important conditions for a parallel aggregation to execute accurately is **associativity** of the combination operation.

An operation `⊕` is associative if:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

When this holds, the engine can split data into partitions, compute local results, and merge them in various groupings while preserving results per operation semantics.

### Integer Addition

```java
int total = numbers.parallelStream()
    .reduce(0, Integer::sum);
```

Java integer addition has fixed-width overflow behavior; modular bit-width addition is associative, so parallel merging yields the same bit-level result as sequential summing. If business logic cannot tolerate overflow, use a wider type, overflow checks, or an exact numeric representation.

### Floating-Point Addition

`double` addition is not strictly associative due to rounding at each step:

\[
(a+b)+c \ne a+(b+c)
\]

in some cases. Hence, `double` totals can show small discrepancies between sequential and parallel modes due to differing summation order.

```java
double sequential = values.stream()
    .mapToDouble(Double::doubleValue)
    .sum();

double parallel = values.parallelStream()
    .mapToDouble(Double::doubleValue)
    .sum();
```

Both results are typically close, though not necessarily bit-for-bit identical. When comparing, use an acceptable tolerance or a numerically stable summation algorithm. For currency, prefer `BigDecimal` or integer smallest units rather than `double`.

### Identity and Combiner Must Be Compatible

`reduce(identity, accumulator, combiner)` must satisfy contract requirements: the identity must be a valid neutral element; accumulator and combiner must combine compatibly; the reduction must preserve semantics when data is partitioned.

Integer sum example:

```java
int total = numbers.parallelStream()
    .reduce(0,
            (subtotal, value) -> subtotal + value,
            Integer::sum);
```

For another aggregation, you cannot choose an arbitrary identity. Multiplication requires identity 1; string concatenation requires an empty string. If the identity is not neutral, results can be skewed or corrupted when the engine spawns multiple processing branches.

### Do Not Use reduce to Mutate a Mutable Object

Incorrect example:

```java
List<String> allNames = names.parallelStream()
    .reduce(
        new ArrayList<>(),
        (list, name) -> {
            list.add(name);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

`reduce` is designed for value-based combination, not for using a mutable identity as a container to mutate. During parallel execution, the identity may be passed across multiple branches; mutating that shared object violates reduce's assumptions.

To accumulate into a mutable structure, use `collect`:

```java
List<String> allNames = names.parallelStream()
    .collect(ArrayList::new, List::add, List::addAll);
```

`collect` uses the supplier to create fresh containers per partition, the accumulator to add elements into local containers, and the combiner to merge containers. This is the right model for mutable reduction when functions obey the contract.

### Collectors and CONCURRENT/UNORDERED Characteristics

A Collector comprises a supplier, accumulator, combiner, and finisher, along with characteristics such as `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH`. Not every collector permits sharing one container across threads. A concurrent collector is only valid when it declares `CONCURRENT` and source/ordering properties allow it.

Example:

```java
Map<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

`groupingBy` may need to merge multiple intermediate maps in parallel mode. With suitable data and when encounter order is unneeded, consider `groupingByConcurrent`:

```java
ConcurrentMap<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::region,
        Collectors.counting()
    ));
```

`groupingByConcurrent` does not guarantee element encounter order within each group. Selecting a collector should account for ordering requirements, group count, key distribution, and contention when multiple threads update the same group.

## 5. Stateful Operations and Parallelism Limits

Not every Stream operation processes each element completely independently.

| Operation | Characteristic | Consequence in Parallel |
|---|---|---|
| `filter`, `map` | Usually stateless if passed functions are stateless | Easy to partition elements when no state is shared |
| `distinct` | Stateful; must identify duplicate elements | May require coordination across partitions and memory |
| `sorted` | Stateful; must sort all relevant elements | Typically needs a coordination/merge phase, potentially reducing parallel gains |
| `limit`, `skip` | Position-dependent on ordered Streams | Can incur overhead to preserve exact encounter order |
| `reduce`, `collect` | Aggregates results | Requires contract-compliant identity, accumulator, combiner, or collector |

A single pipeline can mix stateless and stateful operations. For example, `filter` and `map` can run independently per element, whereas `sorted` must coordinate data before emitting properly ordered results. The cost of stateful operations can dominate the whole pipeline.

### Short-Circuiting and Work Cancellation

Operations such as `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` can terminate early once enough information is found. In parallel execution, multiple branches may be running when one branch discovers a matching result. Stopping other branches may not happen instantaneously; tasks already started may finish partially.

Therefore, do not put irreversible side effects into `anyMatch`'s predicate and expect a fixed number of invocations. If each element must be processed precisely, separate the pure search step from the side-effecting step.

### Ordered Streams and Limiting Operations

`limit(n)` on a Stream with encounter order must return the exact first n elements (or fewer if the source is shorter). In parallel, this can require coordination to identify which elements belong to the first n. If order does not matter, `unordered()` gives the engine more flexibility, though it alters the result contract.

## 6. Thread Safety, Memory Visibility, and Side Effects

### Sharing Mutable State Causes Race Conditions

If multiple workers read and write the same mutable object without proper synchronization, results can depend on scheduling. Collections such as `ArrayList`, `HashMap`, and `HashSet` are unsafe for arbitrary concurrent mutation.

Using `synchronized`, locks, or atomics can prevent certain race conditions, but does not automatically make a pipeline clear or efficient. Locks can serialize parallel execution; side-effect ordering can still vary; exceptions or retries still require handling.

Prefer pure transformations, thread-local results, and contract-compliant collectors. When external state must be updated, perform it at an explicit boundary with idempotency or appropriate transactions.

### Do Not Rely on Thread Assignment

Parallel Streams commonly use the Fork/Join framework and the common ForkJoinPool in standard Java implementations. Do not assume an element is pinned to a specific thread, that one thread processes the whole pipeline, or that thread IDs reflect business order. The engine is free to split and combine work.

If calling external APIs, writing to a database, or sending emails, consider concurrency limits, timeouts, retries, and backpressure. Parallel Stream is not a general-purpose I/O task orchestrator; blocking operations can occupy workers and starve other tasks sharing the pool.

### Exceptions in Parallel Execution

An exception thrown in one branch can propagate to the terminal operation; other branches may have already started or partially completed. Do not assume side effects are rolled back when one branch fails. Streams do not provide automatic transactions for side effects.

When atomicity is required, compute pure results first and then commit changes using an appropriate transaction or business mechanism. For external side effects, design dedicated idempotency and compensation.

## 7. Why Parallel Is Not Always Faster

### Splitting, Scheduling, and Merging Overhead

Parallelism can reduce compute time when enough independent work exists. However, it adds overhead:

- Partitioning the data source.
- Creating and scheduling tasks.
- Synchronizing or transferring results between workers.
- Merging intermediate results.
- Contending on CPU, memory, caches, and bandwidth.

With a list of a few dozen elements or a mapper doing tiny arithmetic, coordination overhead can exceed the saved time.

### Source Splittability

Sources such as arrays or `ArrayList` generally split cleanly by index. Linked structures or poorly splittable data sources can yield unbalanced partitions or expensive splits. `Spliterator` provides traversal and splitting mechanics; characteristics like `SIZED`, `SUBSIZED`, and `ORDERED` affect scheduling efficiency.

If one partition takes far longer than others, a single worker can become a bottleneck even after other workers finish. Balanced splits and relatively uniform per-element cost improve efficiency.

### Amdahl's Law and Unparallelizable Sections

If only part of a program can run in parallel, the sequential portion still caps overall speedup. Additionally, locking, shared-state access, and stateful operations reduce effective parallelism.

A pipeline with many independent `map` steps that ends by sorting all data or updating a sequential resource may not achieve expected speedups. Measure the entire pipeline, not just the mapper.

### Blocking I/O and the Common Pool

Parallel Streams generally fit CPU-bound work with substantial processing time. For operations waiting on network, disk, or external services, workers can block for long periods. Using the common pool can also contend with other components in the same JVM. When coordinating I/O, concurrency limits, retries, and timeouts, an executor or dedicated concurrency library is usually easier to control.

## 8. Comparative Example: Aggregating Revenue by Region

Suppose `orders` is an immutable list of orders throughout the computation. The goal is calculating total amount per region for paid orders.

### Sequential Version

```java
Map<String, Long> revenueByRegion = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.summingLong(Order::amountInCents)
    ));
```

### Parallel Version

```java
Map<String, Long> revenueByRegion = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.summingLong(Order::amountInCents)
    ));
```

Both approaches can produce the exact same region-to-total mapping because:

- Predicates and mappers do not mutate shared state.
- `amountInCents` is an integer value in cents.
- Addition is associative in Java's integer domain.
- The collector manages accumulating and combining groups.
- Element order in the map result is not required.

If orders inside each group need chronological ordering, add an explicit sort per group or process after grouping. Do not rely on incidental map order or worker completion order.

If one region has vastly more orders than others, multiple workers may contend on the same bucket in `groupingByConcurrent`; the concurrent collector is not guaranteed to always outperform `groupingBy`. Data distribution and group count strongly affect performance.

## 9. Verifying Equivalence Between Sequential and Parallel

### Define the Contract Before Measuring

First state clearly at what level results must be equivalent:

- Comparing a set of elements or an ordered list?
- Are duplicate elements preserved?
- What numeric precision tolerance is acceptable?
- Under what conditions must exceptions occur?
- Which side effects are permitted and must they be ordered?
- Is source data immutable throughout the pipeline?

Without clarifying these points, a simple `assertEquals` test can miss business discrepancies or trigger false failures due to unrequired ordering.

### Test Across Multiple Data Sizes and Distributions

Compare sequential and parallel results with:

- Empty lists, single elements, and large datasets.
- Data with duplicate elements or skewed grouping keys.
- Null values if allowed by the model.
- Values near numeric limits and rounding edge cases.
- Ordered sources and sources without guaranteed order.
- Fast mappers, CPU-heavy mappers, and failing mappers.

For results where order does not matter, normalize or convert to a suitable comparison structure before asserting. For ordered outputs, compare lists exactly and verify tie-breakers.

### Test Custom reduce and Collectors

If writing custom collectors or reductions, verify their properties:

1. Identity leaves results unchanged when combined.
2. Combiner produces results equivalent to the accumulator processing all data.
3. Splitting data into various partitions and merging in multiple groupings still yields accurate results.
4. Collector never shares mutable containers outside contract.
5. Results do not depend on partition order if order is not required.

A helpful test technique is creating multiple data split patterns and comparing merged results against a sequential reference. Property-based testing can generate varied datasets to verify general invariants rather than a single fixed example.

### Benchmark Properly

Do not measure with a single `System.currentTimeMillis()` call around a small pipeline and draw conclusions. The JVM performs JIT compilation, warm-up, garbage collection, and load shifts. Use JMH for Java benchmarks with representative data, multiple runs, warm-up, proper forking, and dead-code elimination prevention.

Benchmark across varying input sizes and monitor throughput, latency, allocation, CPU utilization, and contention. A pipeline might be faster on large datasets yet slower on small ones. Choose the execution mode based on measurements in a realistic environment.

## 10. Checklist for Choosing Sequential vs. Parallel

| Question | If "Yes" | Consideration |
|---|---|---|
| Can each element be processed independently? | No data dependencies between elements | Favorable for parallel |
| Are processing functions stateless and non-interfering? | Do not mutate source or shared state | Favorable for parallel |
| Does the aggregation have associativity and a valid identity? | Can split and merge while preserving results | Favorable for parallel |
| Must the result preserve encounter order? | Yes, and ordering is critical | Consider sequential or order-preserving operations; measure cost |
| Is the dataset large enough and easily splittable? | Yes | Potential upside from parallelism |
| Is the pipeline mostly waiting on I/O or service calls? | Yes | Consider dedicated concurrency mechanisms |
| Are there non-idempotent side effects? | Yes | Separate from pipeline or design explicit orchestration |
| Is the common pool under heavy load? | Yes | Evaluate resource contention before using parallel Stream |

There is no universal element-count threshold applicable to every program. Per-element cost, source splittability, core count, memory, and concurrent pipelines all influence the decision.

## 11. Common Misconceptions

**"Replacing `stream()` with `parallelStream()` always gives identical results."** False if the pipeline has side effects, invalid reductions, shared state, or unpreserved ordering requirements.

**"Parallel Streams are always faster."** False. Splitting tasks, scheduling, synchronization, and merging results all have costs. Small datasets or cheap work rarely benefit.

**"Parallel `forEach` still preserves List order."** False. `forEach` does not guarantee encounter order in parallel Streams. Use `forEachOrdered` when order is required and measure the cost.

**"Using AtomicInteger makes all side effects safe."** Atomics only protect the individual atomic operation; they do not make overall logic order-independent, prevent optimization elision of side effects, or provide transactions.

**"You can use `reduce` to mutate an ArrayList."** Do not. Mutable reduction belongs in `collect`, where the supplier creates local containers and the combiner merges them.

**"The same `double` sum must be bit-identical in every mode."** Not necessarily. Floating-point addition is not strictly associative; grouping order can introduce minor differences.

**"Parallel Streams automatically manage all errors and roll back side effects."** False. Streams are not a transaction engine; other branches may have already executed when one branch throws an exception.

## 12. Self-Check Questions

1. What is encounter order? Why can `parallelStream().forEach(...)` print elements in a different order than the source list?
2. When can `findFirst()` and `findAny()` return different results?
3. Why do `filter` and `map` usually parallelize more easily than `sorted` or `distinct`?
4. What conditions must a `reduce` operation satisfy regarding identity, accumulator, combiner, and associativity?
5. Why can `double` produce different sums between sequential and parallel runs?
6. Why is `parallelStream().forEach(list::add)` unsafe with `ArrayList`? What declarative alternative fits better?
7. When can `groupingByConcurrent` be useful, and why is it not always faster than `groupingBy`?
8. Why does a CPU-bound pipeline generally suit parallel Streams better than a pipeline waiting on many HTTP calls?
9. What must be verified before claiming two execution modes are equivalent?

Start with the result contract and the properties of your transformations. When source data is untouched, functions avoid shared state, aggregations satisfy their contracts, and ordering is handled as required, the engine can switch execution schedules between sequential and parallel while preserving the program's promised outcomes.

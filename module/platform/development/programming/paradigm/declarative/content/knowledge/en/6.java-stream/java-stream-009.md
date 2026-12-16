# Pipelines with Side Effects and Limits on Optimization Rights

## 1. A Pipeline Describes Transformations, Not Immediately Executed Statements

Java Streams allow describing data processing by composing operations such as `filter`, `map`, `flatMap`, `sorted`, `distinct`, and terminal operations such as `toList`, `reduce`, `collect`, `count`, or `forEach`.

Example:

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
```

The pipeline expresses that we want to retain paid orders, transform each order into its customer name, and collect the results into a list. Intermediate operations such as `filter` and `map` generally do not traverse data immediately. They construct the pipeline; the terminal operation triggers processing.

This creates a declarative style at the transformation level: the author specifies predicates and mappings, while the Stream API coordinates source traversal and passing data through stages. However, Stream is not a general-purpose query optimizer like a relational database management system. It follows a specific set of execution rules, and the author must still adhere to each operation's contract.

## 2. What Is a Side Effect?

A side effect is behavior in a computation that mutates or observes state outside the value returned by that computation. Common examples:

- Writing to a variable, list, or mutable object outside the lambda.
- Writing to a database, file, or cache.
- Sending emails, notifications, or calling APIs.
- Writing logs, incrementing counters, or emitting metrics.
- Reading the system clock, random numbers, or state that can change while the pipeline runs.

Compare two ways of writing this:

```java
// Transformation producing a new result
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();

// Lambda mutating external state
List<String> collectedNames = new ArrayList<>();
orders.stream()
    .filter(Order::isPaid)
    .forEach(order -> collectedNames.add(order.customerName()));
```

The first approach describes transformations and lets the terminal operation build the result list. The second writes each element into an existing list. Both may yield the same data sequentially, yet the second introduces side effects and depends on how the pipeline executes.

Version note: `Stream.toList()` was added in Java 16. On Java 8 through Java 15, use `.collect(Collectors.toList())` to collect results.

Side effects are not always wrong. Writing data or sending notifications is a real requirement in many applications. The issue is where they are placed, how ordering and errors are controlled, and whether they are allowed to affect computation correctness.

## 3. Stateless and Non-Interfering: The Contract of Behavioral Parameters

Functions passed to Stream operations are called behavioral parameters. They generally must satisfy two important requirements:

- **Stateless:** the function's result does not depend on state that may change while the pipeline is running.
- **Non-interfering:** the function does not modify the data source being traversed by the Stream, unless the source is designed to support concurrent modification under its own contract.

Example of pure functions with no dependence on external state:

```java
Predicate<Order> paid = order -> order.status() == Status.PAID;
Function<Order, String> customerName = Order::customerName;
```

Example of a lambda depending on mutable state:

```java
Set<String> seen = new HashSet<>();

List<Order> firstOrders = orders.stream()
    .filter(order -> seen.add(order.customerId()))
    .toList();
```

The `filter` lambda both checks a condition and mutates `seen`. The result depends on element processing order and the set's state. When switched to `parallelStream()`, multiple threads can access `seen` concurrently, causing race conditions or unintended nondeterministic results.

If the goal is removing duplicates according to `equals`, use `distinct()`:

```java
List<String> customerIds = orders.stream()
    .map(Order::customerId)
    .distinct()
    .toList();
```

If a more complex uniqueness rule based on business keys is needed, explicitly model a grouping operation or use a controlled data structure instead of hiding state mutation inside `filter`.

## 4. Why Side Effects in Intermediate Operations Are Dangerous

Intermediate operations are designed to describe transformations. Placing side effects inside `map`, `filter`, or `peek` can cause a program to rely on details the Stream does not guarantee.

### `peek` Is Not Where Business Logic Belongs

`peek` is primarily useful for observing or debugging a pipeline:

```java
long count = orders.stream()
    .peek(order -> System.out.println(order.id()))
    .count();
```

Do not rely on `println` definitely running for every element. If the source has a known size and the terminal operation can compute the result directly from that metadata, the implementation may elide pipeline traversal and never invoke `peek`. The example above may return the right count without printing each order ID.

This rule applies more broadly than `peek`: the implementation may elide executing a stage or behavioral parameter if doing so does not alter the specified result. Therefore, do not use intermediate operations to write data, increment business counters, send notifications, or execute actions the application must guarantee to complete.

### Side Effects May Not Occur Due to Short-Circuiting

Terminal operations such as `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` can terminate early once enough information is available to return a result. In that case, not every source element is processed.

```java
boolean hasOverdue = orders.stream()
    .peek(order -> audit(order.id()))
    .anyMatch(Order::isOverdue);
```

Upon encountering the first overdue order, `anyMatch` can stop. Subsequent orders are not necessarily traversed, so `audit` cannot be treated as a complete audit log of all orders.

### Stage Ordering and Side Effects

Changing the order of `map`, `filter`, or `peek` can alter side effects, exceptions, and invocation counts. Example:

```java
orders.stream()
    .map(order -> enrichAndLog(order))
    .filter(OrderView::isPaid)
    .toList();
```

Here `enrichAndLog` is invoked before filtering. Moving the filter earlier changes call counts and logs. An optimizer can only transform a computation while preserving promised semantics; side effects render many seemingly harmless transformations invalid.

## 5. `forEach` and `forEachOrdered`: Terminal Actions Still Need Clear Rules

When you genuinely need to perform an action for each element, `forEach` is the explicit terminal operation:

```java
orders.stream()
    .filter(Order::isPaid)
    .forEach(order -> notificationService.notifyPaid(order));
```

On a sequential stream with encounter order, actions generally happen in traversal order. However, if the pipeline runs in parallel, `forEach` does not guarantee action order. Elements may be processed across multiple threads.

`forEachOrdered` guarantees actions execute in encounter order if the source is ordered:

```java
orders.parallelStream()
    .filter(Order::isPaid)
    .forEachOrdered(order -> writeAuditRecord(order));
```

`forEachOrdered` can reduce parallelizability because observable ordering must be preserved. Per-element actions have a happens-before relationship in encounter order, though this does not make the entire operation an atomic transaction. If the fifth action fails, earlier actions may have already completed, and remaining ones are not guaranteed to run.

Choose according to business requirements:

- Order unnecessary and actions independent: consider `forEach` with a parallel stream.
- Order matching source required: consider `forEachOrdered` or a sequential stream.
- Aggregated result needed: prefer `collect` or `reduce` instead of mutating external state.
- All-or-nothing guarantee across actions required: use an appropriate transaction or workflow; Stream provides no rollback mechanism for side effects.

## 6. Parallel Streams and Shared State

Parallel Streams split the source into partitions for processing across multiple threads, then combine results. This can increase throughput when computation is substantial, independent, and cleanly splittable. It also exposes bugs caused by shared state.

Unsafe example:

```java
List<String> names = new ArrayList<>();

orders.parallelStream()
    .map(Order::customerName)
    .forEach(names::add);
```

`ArrayList` does not support concurrent writes from multiple threads. The program may lose elements, corrupt internal state, or produce unstable results.

Replace this with result collection:

```java
List<String> names = orders.parallelStream()
    .map(Order::customerName)
    .toList();
```

The Stream runtime manages creating and combining results according to the terminal operation's contract. If a custom collector is needed, use `collect` with a supplier creating new containers, an accumulator updating the partition's container, and a combiner merging containers. Do not use a single mutable container as shared state across all parallel branches.

### Synchronization Alone Does Not Solve Everything

Wrapping a list with `Collections.synchronizedList` or using `AtomicInteger` solves only part of the concurrent access issue. It does not automatically guarantee:

- Element order matching encounter order.
- Exactly-once side effects across retries.
- Atomic pipeline completion.
- Absence of lock contention degrading performance.
- Outcomes matching business semantics.

If each element needs to update an external service, locking an in-JVM variable does not establish a distributed transaction with that service.

## 7. Using reduce Properly: The Combination Operation Must Fit

`reduce` combines elements into a single value. For consistent results in parallel execution, the combination operation must be associative, and the identity must match the accumulator.

Integer addition example:

```java
int total = numbers.parallelStream()
    .reduce(0, Integer::sum);
```

Integer addition under Java's fixed-width wrapping overflow semantics remains associative modulo the numeric width, though it may not reflect intent if business logic expects overflow detection.

Example of subtraction unsuitable for arbitrary association:

```java
int result = numbers.parallelStream()
    .reduce(0, (left, right) -> left - right);
```

Subtraction is not associative: `(a - b) - c` differs from `a - (b - c)`. When the runtime splits data into branches and combines them in a different order, the result can change.

With floating-point numbers, addition can also exhibit small rounding discrepancies when grouping order changes. If financial precision is required, pick an appropriate numeric type and computation strategy rather than assuming every parallel reduction matches sequential results bit-for-bit.

### Do Not Use reduce to Mutate a Mutable Object

Do not write a reduction sharing a `StringBuilder` or mutable collection as identity. `reduce` is designed for value-based combination under its contract; mutable reduction should use `collect`:

```java
String joined = words.stream()
    .collect(Collectors.joining(", "));
```

The Collector manages accumulation containers and how containers are combined. For custom collectors, the supplier must create an appropriate container per partition; the combiner must merge them accurately; the accumulator must adhere to the contract without relying on unsafe shared state.

## 8. Stateful Intermediate Operations and Memory Cost

Not every intermediate operation can process each element independently. Some operations need to retain state or wait for multiple elements before emitting output.

| Operation | Characteristic | Potential Impact |
| --- | --- | --- |
| `filter`, `map` | Usually stateless | Can process per element in a fused pipeline |
| `distinct` | Stateful | Must track seen elements; memory can grow with distinct count |
| `sorted` | Stateful | Usually must collect elements before emitting in sorted order |
| `limit`, `skip` | Stateful/short-circuiting depending on context | May incur extra coordination in ordered parallel runs |
| `flatMap` | Expands one element into many | Output size can be much larger than source |

Stateful operations are not wrong; they simply carry different costs and execution constraints. On large datasets, `sorted` may consume substantial memory; `distinct` must store seen elements; `limit` on an ordered parallel stream may need coordination to pinpoint exact prefix elements.

When ordering has no meaning, `unordered()` can give the runtime more freedom to run certain parallel operations more efficiently. However, calling `unordered()` discards the encounter-order guarantee downstream. Only use it when business logic truly does not depend on order.

## 9. Stream Has No Global Query Optimizer Like SQL

A database management system can parse an entire query into a logical plan, estimate costs, and choose a physical plan based on statistics, indexes, and data distribution. Java Streams provide a pipeline model with evaluation rules and library/runtime-level optimizations, but do not promise an equivalent global query optimizer.

This has several consequences:

- Do not assume the runtime automatically reorders every `filter` and `map` to reduce cost.
- Do not assume a predicate is pushed down to an external data source. That only happens if a library or provider implements its own mechanism.
- Do not assume Stream automatically selects the best algorithm using business data statistics.
- Do not put side effects into expressions and expect an optimizer to always invoke them in written order.

Pipelines may be implemented by fusing stages to avoid creating intermediate collections per step. The JVM JIT may also inline or optimize hot code. These optimizations depend on implementation and runtime; they do not turn Stream into a query planner that arbitrarily rewrites semantics.

### Operation Order Still Matters

Suppose only the names of paid orders are needed. If `isPaid` is cheap and `customerName` is expensive, the following avoids calling `customerName` for non-matching orders:

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
```

Swapping to `map` before `filter` can require extracting names for all orders and alter behavior if the mapper throws exceptions or has side effects. Order operations according to semantics and transformation cost, and rely only on guarantees documented by the API.

## 10. Short-Circuiting and Elements Actually Processed

Operations such as `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, and `limit` can finish once enough data is available to return a result. This is very useful for large or infinite streams, but means side effects in a pipeline cannot be treated as actions applied to the whole source.

Example:

```java
Optional<Order> firstOverdue = orders.stream()
    .filter(Order::isOverdue)
    .findFirst();
```

A stream with encounter order can stop after finding the first matching element. With `findAny`, the runtime may return any matching element, especially in parallel streams.

With infinite sources, short-circuiting operations can yield finite results:

```java
List<Integer> firstTen = Stream.iterate(0, n -> n + 1)
    .limit(10)
    .toList();
```

Conversely, operations requiring all data such as `sorted` cannot complete on an unbounded infinite source. When designing pipelines, identify which operations can stop early and which must observe the entire source.

## 11. Encounter Order and Parallel Results

Some sources have encounter order, such as lists. Others have no defined order, or a pipeline can drop the ordering requirement via `unordered()`.

- `forEach` on a parallel stream does not guarantee action invocation order.
- `forEachOrdered` preserves encounter order if present, at the potential cost of reduced parallelism.
- `findFirst` requires the first element in encounter order when the source is ordered.
- `findAny` permits selecting any matching element and is usually friendlier to parallelism.
- `unordered()` can give the runtime more freedom, but changes what the program may assume about ordering.

Order is not merely presentation. It can affect results if the pipeline uses `limit`, `skip`, `findFirst`, `distinct`, or business logic relying on "the first element". Do not discard order constraints just for speed if order is meaningful.

## 12. Exceptions and Partial Side Effects

Lambdas can throw exceptions during evaluation. Exceptions normally propagate out of the terminal operation and abort the pipeline. However, actions already performed before the failure occurred are not automatically undone.

Example:

```java
orders.stream()
    .filter(Order::isPaid)
    .forEach(order -> paymentGateway.capture(order));
```

If capturing succeeds for some orders and a subsequent call fails, Stream does not roll back already-captured transactions. If the application retries the entire pipeline, already-processed orders may be captured again unless the service supports idempotency.

For external actions, design:

1. **Idempotency:** repeating the same request does not create duplicate side effects.
2. **Progress tracking:** knowing which elements already succeeded.
3. **Failure policy:** abort all, continue with remaining elements, or record failures in a separate result.
4. **Transactions or workflows:** defining commit/rollback boundaries and compensation when external services lack shared transactions.
5. **Controlled retries:** distinguishing transient errors from unrecoverable business errors.

Stream only coordinates traversal and invokes lambdas. It is not a transaction manager, message broker, or workflow engine.

## 13. Separating Pure Computation from Side-Effecting Steps

A testable design divides the work into two parts:

1. Use a pipeline to filter, map, and construct the list of actions to perform.
2. Use a separate step to execute actions, record outcomes, and handle errors.

Example:

```java
List<PaymentCommand> commands = orders.stream()
    .filter(Order::isPaid)
    .filter(Order::needsCapture)
    .map(order -> new PaymentCommand(order.id(), order.amount()))
    .toList();

for (PaymentCommand command : commands) {
    paymentGateway.capture(command);
}
```

The Stream part creates commands from data. The loop part makes side-effecting actions explicit and allows adding logging, retries, transactions, or per-command error handling.

For high volumes, use batching or a dedicated workflow instead of holding all commands in memory. The key principle is making side-effect boundaries explicit and trackable.

## 14. Stream Resources and Lifecycle

A Stream can only be consumed once. After a terminal operation, the same pipeline cannot be reused like a collection. If multiple independent computations are needed, create a new Stream from the source or explicitly store intermediate results.

Some sources are closeable resources, such as `Files.lines`:

```java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
```

The `try` block ensures the Stream is closed to release source resources. Not every Stream needs closing, but when an API creates a Stream tied to a file, socket, or other resource, read its contract and manage its lifecycle accordingly.

## 15. When Do Parallel Streams Help?

Parallel streams can help when:

- The data source splits efficiently.
- Element count is large enough to offset task-splitting and result-combining overhead.
- Per-element computation is relatively independent and sufficiently CPU-intensive.
- Functions are stateless, non-interfering, and free of shared-state contention.
- Ordering requirements are unneeded where order constraints can be relaxed.

They can be ineffective or risky when:

- Data is small and computation is trivial.
- The pipeline contains `sorted`, `distinct`, ordered `limit`, or coordination-heavy operations.
- Each element calls network services, disk, or blocking operations.
- There is shared state, locking, or writing to a sequential resource.
- Strict action ordering or a transaction across the entire job is required.
- The program runs in a thread-constrained environment or shares the common ForkJoinPool with other workloads.

Do not switch to parallel merely because the syntax is concise. Measure with representative data and loads close to the deployment environment.

## 16. Measuring and Testing Pipelines

To evaluate a pipeline, measure both output and execution behavior:

- **Correctness:** does the output satisfy business conditions?
- **Evaluation count:** how many times are lambdas invoked under short-circuiting or optimizations?
- **Ordering:** do results and side effects respect required encounter order?
- **Concurrency:** are there race conditions, lost updates, or lock contention?
- **Memory:** do stateful operations retain too many elements or create large intermediate structures?
- **Performance:** measure latency, CPU, allocations, and throughput across sequential and parallel streams.
- **Resilience:** if a lambda throws an exception after some actions, can external state be identified and resumed?

Do not write tests depending on call counts of `peek` or an intermediate operation when the API permits eliding stages. Test specified results and place instrumentation at points with explicit contracts. For JVM performance, use a proper benchmark tool like JMH, avoiding conclusions from a single manual run where JIT warm-up, garbage collection, and caches can skew measurements.

## 17. Pre-Production Pipeline Checklist

Before finalizing a pipeline, check:

1. Are lambdas stateless and non-interfering?
2. Are any side effects sitting inside `map`, `filter`, or `peek`?
3. Could a short-circuiting terminal operation process only part of the source?
4. Does the pipeline run in parallel; if so, is shared state safe and is the result still right?
5. Is encounter order needed; do any operations drop order or pay a cost to preserve it?
6. If using `reduce`, do identity and accumulator/combiner satisfy the associativity contract?
7. If using `collect`, do supplier, accumulator, and combiner coordinate properly in parallel?
8. Are stateful operations such as `distinct`, `sorted`, `skip`, or `limit` applied over large data?
9. If an exception occurs, which side effects have already completed and is retrying safe?
10. Is the Stream tied to resources that must be closed?
11. Has performance been measured on representative data?

## Conclusion

Java Streams express data transformations via pipelines and defer execution until a terminal operation. This flexibility allows the runtime to fuse stages, stop early, or run in parallel, while also limiting what authors may assume about invocation counts, ordering, and stage execution.

Behavioral parameters should be stateless and non-interfering. Avoid side effects inside intermediate operations, use `collect`/`reduce` according to contract to produce results, and place data writes or service calls in steps that can be tracked, retried, and error-handled. Streams do not provide transactions or global query optimization automatically; understanding those limits keeps pipelines both accurate and appropriately performant.

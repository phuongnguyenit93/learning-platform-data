# Parallel Streams and Safety Conditions for Transformations

Java Streams allow expressing pipelines via transformations such as filter, map, flatMap and terminal operations such as reduce, collect. Switching a stream to parallel mode lets the runtime partition the data source, process chunks concurrently, and merge the results.

However, adding a parallel call does not automatically make a pipeline correct or faster. Functions in the pipeline must satisfy specific conditions: they must not interfere with the source during processing, they must avoid shared state susceptible to concurrent mutation, and aggregation operations must follow valid combination laws. If results depend on order, execution timing, or a shared mutable variable, parallel streams can introduce race conditions, unstable results, or overhead exceeding benefits.

This lesson belongs to the **Dataflow in Java** chapter of the DATAFLOW_PROGRAMMING module. It focuses on how parallel streams divide work, safety conditions for transformations, reduce and Collector, encounter order, shared state, ForkJoinPool, performance limits, and a Java 17 example.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a parallel stream splits a source, processes chunks, and merges results.
2. Distinguish sequential streams from parallel streams.
3. Apply non-interference and stateless behavior principles to pipeline lambdas.
4. Identify race conditions caused by shared mutable variables or side effects.
5. Verify associativity, identity, and compatibility of reduce operations.
6. Choose reduce or collect matching the target result type.
7. Understand the role of Collector characteristics such as CONCURRENT and UNORDERED.
8. Explain the impact of encounter order and stateful operations.
9. Recognize when common ForkJoinPool, blocking I/O, or nested parallelism cause issues.
10. Measure performance and decide on parallel stream usage based on real workloads.

## 2. How Does a Parallel Stream Do Its Work?

A stream pipeline typically has three parts:

- **Source:** data source such as a List, array, range, or generator.
- **Intermediate operations:** transformations such as filter, map, distinct, and sorted.
- **Terminal operation:** finishing operation such as sum, reduce, collect, count, or forEach.

In a sequential stream, the pipeline processes data along a single logical execution stream. In a parallel stream, the source can be split into smaller chunks; each chunk is processed independently where possible, and partial results are then merged.

~~~mermaid
flowchart TD
    S["Source collection"] --> P["Split into partitions"]
    P --> A["Worker A: filter/map"]
    P --> B["Worker B: filter/map"]
    P --> C["Worker C: filter/map"]
    P --> D["Worker D: filter/map"]
    A --> R["Combine partial results"]
    B --> R
    C --> R
    D --> R
    R --> O["Terminal result"]
~~~

For example, a list of one million orders can be partitioned into regions. Each worker filters valid orders and sums amounts within its region. Those partial sums are then added together.

### 2.1. Enabling Parallel Mode

You can create a parallel stream directly from a collection:

~~~java
long total = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Or switch an existing stream:

~~~java
long total = orders.stream()
    .parallel()
    .filter(Order::isPaid)
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Calling sequential() switches the pipeline back to sequential mode before the terminal operation. Execution mode is a pipeline-wide property; do not mix assumptions that individual intermediate operations will choose separate threads on their own.

### 2.2. Splitting the Source Is Part of Performance

Parallel streams must split the source into sufficiently independent chunks. Java uses Spliterator to traverse and partition sources.

Sources typically easy to split:
- Arrays and array-backed lists.
- ArrayList.
- Primitive ranges such as IntStream.range.
- Sources whose Spliterator supports balanced splitting.

Sources that can be hard or costly to split:
- Large LinkedLists.
- Iterators without efficient splitting.
- Streams read sequentially from sockets or files.
- Sources where every element requires accessing a slow shared service.

Splittability, balance across partitions, and partition creation cost directly affect speedup.

## 3. First Condition: Non-Interference

Non-interference means behavioral parameters in a pipeline must not modify the data source while the pipeline is running, unless the source has a specific contract permitting that behavior.

Unsafe example:

~~~java
List<Integer> numbers = new ArrayList<>(
    List.of(1, 2, 3, 4, 5)
);

numbers.parallelStream().forEach(value -> {
    numbers.add(value * 10);
});
~~~

The pipeline is traversing numbers while the lambda adds elements to that same collection. This can cause exceptions, undefined results, or implementation-dependent behavior.

The safe approach is producing a separate result:

~~~java
List<Integer> expanded = numbers.parallelStream()
    .map(value -> value * 10)
    .toList();
~~~

Stream.toList(), available since Java 16, returns an unmodifiable list. If a mutable collection is needed, use an appropriate collector such as Collectors.toCollection(ArrayList::new).

### 3.1. Do Not Mutate the Source While the Pipeline Uses It

If the original data must be updated:
- Complete the pipeline first, then perform updates.
- Create an immutable snapshot for processing.
- Use a data structure with an appropriate concurrency contract, if semantics permit.
- Separate reading and writing into distinct phases.

A thread-safe collection does not automatically make every pipeline safe if concurrent modification alters the set of elements being traversed.

## 4. Second Condition: Stateless Behavior

A behavioral parameter is stateless when its result does not depend on mutable state modified while the pipeline runs.

Unsafe example:

~~~java
int[] counter = {0};

List<Integer> values = IntStream.range(0, 1000)
    .parallel()
    .map(value -> {
        counter[0]++;
        return value;
    })
    .boxed()
    .toList();
~~~

Multiple workers increment counter[0] concurrently. Incrementing is not atomic, so updates can be lost. Even switching to AtomicInteger introduces contention on the shared counter and makes the pipeline non-reproducible.

If the goal is counting elements, use the terminal operation:

~~~java
long count = IntStream.range(0, 1000)
    .parallel()
    .count();
~~~

### 4.1. Lambdas Should Compute Results from Input

A good map operation takes the form:

\[
output = f(input)
\]

The same input and immutable context yield the same output. Examples:
- Mapping Order to amount.
- Normalizing product codes.
- Computing hashes from record contents.
- Checking an independent condition per element.

A transformation with side effects such as sending emails, updating a database, or incrementing global variables must be managed with a dedicated mechanism. Do not treat parallel streams as a system guaranteeing exactly-once or ordered side effects.

### 4.2. Side Effects May Not Run as Expected

Intermediate operations are lazy. Some terminal operations can compute results without running every behavioral parameter if the answer is already known from the source or pipeline. For instance, count on a known-size source may skip executing map just to count elements.

Therefore, do not put mandatory business logic inside peek or map expecting its side effects to always run.

## 5. Third Condition: reduce Must Be Associative

Parallel reduction splits data into multiple groups. Each group produces a partial result, and the runtime then combines those results.

For the result to remain valid when grouping changes, the combining operation must generally be associative:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Non-overflowing integer addition is a classic example. Subtraction is not associative:

\[
(10 - 3) - 2 \ne 10 - (3 - 2)
\]

Consequently, you cannot arbitrarily replace sequential subtraction with a parallel reduce whose combiner is subtraction.

### 5.1. Identity and Accumulator/Combiner Compatibility

With three-argument reduce, pay attention to:
- Identity is the identity element of the combiner.
- Accumulator must have appropriate associativity.
- Combiner must be associative.
- Accumulator and combiner must be compatible: incorporating an element into an initial result must match creating a partial result and combining.

A wrong identity can produce wrong results even when the accumulator looks reasonable.

Example summing amounts:

~~~java
long total = orders.parallelStream()
    .mapToLong(Order::amountInCents)
    .reduce(0L, Long::sum);
~~~

0 is the identity for addition. Each partition computes a local sum and merges with Long.sum.

### 5.2. Floating-Point and Reproducibility

Double addition can produce small differences when addition order changes due to floating-point rounding. Mathematical addition is associative over ideal real numbers, but not strictly associative in finite floating-point representation.

If exact monetary results are required:
- Use integers in minor units, such as cents, with controlled ranges and overflow handling.
- Or use BigDecimal with explicit scale and rounding policies.
- Avoid rounding partial results if rounding is only meant once at the end.
- If bit-for-bit identical results are required, control both ordering and the summation algorithm.

## 6. Do Not Use reduce to Replace Mutable Collections

A common mistake is calling reduce with a mutable object as the identity:

~~~java
StringBuilder text = words.parallelStream()
    .reduce(
        new StringBuilder(),
        (builder, word) -> builder.append(word),
        StringBuilder::append
    );
~~~

StringBuilder is mutable. The identity can be mutated during reduction, violating the reduce contract for this usage. Results can be wrong or duplicated.

Use collect for mutable reductions:

~~~java
StringBuilder text = words.parallelStream()
    .collect(
        StringBuilder::new,
        StringBuilder::append,
        StringBuilder::append
    );
~~~

collect is designed for mutable containers. The supplier creates containers per processing chunk; the accumulator appends data into the container; the combiner merges partial containers.

If a specific StringBuilder is unnecessary, Collectors.joining() expresses intent more clearly:

~~~java
String text = words.parallelStream()
    .collect(Collectors.joining(", "));
~~~

## 7. Collector and Safe Mutable Reduction

A Collector describes how to create and accumulate mutable results. A collector consists of:
- Supplier: creates an initial container.
- Accumulator: adds an element to a container.
- Combiner: merges two containers.
- Finisher: transforms the container into the final result, if needed.
- Characteristics: describes collector properties.

~~~mermaid
flowchart TD
    S["Supplier"] --> A["Partial container A"]
    S --> B["Partial container B"]
    S --> C["Partial container C"]
    X["Input partitions"] --> A
    X --> B
    X --> C
    A --> M["Combiner"]
    B --> M
    C --> M
    M --> F["Finisher"]
    F --> O["Final result"]
~~~

Each partition receives its own container when the collector does not declare CONCURRENT. Containers are later merged using the combiner. This is why Collectors.toList() or groupingBy works with parallel streams without wrapping an ArrayList in synchronized manually.

### 7.1. groupingBy Example

~~~java
Map<String, Long> totalsByStore = orders.parallelStream()
    .filter(Order::isPaid)
    .collect(Collectors.groupingBy(
        Order::storeId,
        Collectors.summingLong(Order::amountInCents)
    ));
~~~

The collector creates per-partition maps and merges them. There is no need to create an external shared HashMap updated concurrently by workers.

### 7.2. Collector Characteristics

Three common characteristics:

| Characteristic | Meaning |
| --- | --- |
| CONCURRENT | Accumulator can be invoked concurrently on the same result container |
| UNORDERED | Result does not depend on encounter order |
| IDENTITY_FINISH | Accumulation container is the final result, no conversion needed |

A CONCURRENT collector allows multiple threads to accumulate into the same container. With ordered streams, concurrent reduction is only used when the collector has UNORDERED or the stream drops ordering constraints. Otherwise, the runtime may use separate containers and combine them.

Do not declare CONCURRENT merely because a ConcurrentHashMap is used. Both the accumulator and values inside must also be safe under concurrent updates.

### 7.3. groupingBy and groupingByConcurrent

- groupingBy can preserve encounter order within each group per downstream collector contracts; in parallel, local maps may need merging. The default map does not guarantee key iteration order.
- groupingByConcurrent is a concurrent, unordered collector; suited when encounter order is unnecessary and concurrent updates are beneficial.

~~~java
ConcurrentMap<String, Long> countsByStatus = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::status,
        Collectors.counting()
    ));
~~~

Concurrent collectors do not guarantee key order or element order within groups. Use them only when ordering does not affect business results.

## 8. Shared Mutable State and Race Conditions

Do not update shared mutable collections or objects from parallel lambdas.

Unsafe example:

~~~java
List<String> paidIds = new ArrayList<>();

orders.parallelStream()
    .filter(Order::isPaid)
    .forEach(order -> paidIds.add(order.id()));
~~~

ArrayList does not support concurrent writes from multiple threads. Elements can be lost, internal structures corrupted, or exceptions thrown.

Correct approach:

~~~java
List<String> paidIds = orders.parallelStream()
    .filter(Order::isPaid)
    .map(Order::id)
    .toList();
~~~

If a mutable collection is needed afterward, copy into a mutable collection once the pipeline finishes.

### 8.1. Thread-Safe Does Not Mean Efficient

Replacing ArrayList with synchronizedList or a concurrent collection still means every element may contend on locks or cache lines. When the goal is producing a result, collectors are usually better than shared mutable state.

AtomicInteger does not solve every problem either:
- It prevents lost updates for simple increments.
- It does not make multi-step business operations a transaction.
- It can create contention.
- It does not guarantee ordering or reproducibility of side effects.

## 9. Encounter Order and Stateful Operations

A Stream from a List typically has an encounter order. Some operations or terminal operations preserve order, while others can drop ordering requirements.

| Operation | Characteristics |
| --- | --- |
| forEach | Actions may execute in any order |
| forEachOrdered | Executes actions in encounter order |
| findFirst | Honors the first element in encounter order |
| findAny | May return any element; often more flexible in parallel |
| sorted | Must sort everything or coordinate multiple chunks |
| distinct | Stateful to remove duplicates |
| limit/skip | May require coordination to maintain positions on ordered streams |

### 9.1. forEach Does Not Guarantee Order

~~~java
orders.parallelStream()
    .forEach(order -> System.out.println(order.id()));
~~~

Log lines may appear in different orders across runs.

If processing must follow encounter order:

~~~java
orders.parallelStream()
    .forEachOrdered(order -> processInOrder(order));
~~~

forEachOrdered preserves observable order, but can reduce concurrency, especially if actions are heavy or have sequential side effects.

### 9.2. Only Use unordered When Business Logic Permits

unordered() informs the runtime that encounter order need not be preserved. This can let some parallel operations run more efficiently, yet is only valid if results do not depend on ordering.

Never call unordered() just for speed without verifying result semantics first.

## 10. Stateless Operations and Stateful Operations

Intermediate operations fall broadly into two groups:

- **Stateless:** each element can be processed without remembering other elements, such as map and filter.
- **Stateful:** requires coordinating or retaining state across multiple elements, such as sorted and distinct.

In parallel streams, stateful operations can introduce synchronization barriers, buffer data, or require merging state across partitions. Thus, a pipeline of independent maps/filters parallelizes more easily than one heavy on sorted, distinct, or ordered limit.

Stateful does not mean impossible to parallelize. It means coordination costs can be higher and semantics need closer evaluation.

## 11. ForkJoinPool and Execution Resources

In standard Java implementations, parallel streams use ForkJoinPool.commonPool. The common pool is a JVM-wide shared resource, not dedicated exclusively to a single pipeline.

Consequences include:
- Multiple parallel streams in the same process compete for workers.
- A blocking task can tie up a worker for a long time.
- Other libraries using the common pool can be affected as well.
- Streams offer no standard API to assign a dedicated executor per pipeline.

### 11.1. Parallel Streams Suit CPU-Bound Work

Suitable cases:
- Independent computations over large datasets.
- CPU-bound transformations with significant per-element cost.
- Reduces/collects with cheap, valid combining operations.
- Data sources that partition cleanly.

Cases requiring caution:
- HTTP or database calls inside each map.
- Waiting on locks or queues.
- Reading streams from sockets.
- Very tiny work per element.
- Pipelines competing with other tasks on the common pool.

For blocking I/O, use bounded concurrency and explicitly managed executors, or appropriate async/reactive APIs. Parallel streams are not a general-purpose I/O orchestrator.

### 11.2. Nested Parallelism

If a parallel stream launches another parallel stream inside its lambda, multiple layers of tasks compete for the same common pool. This increases overhead, makes latency unpredictable, and can cause starvation when combined with blocking.

Typically, choose one primary level of parallel decomposition. If per-stage concurrency control is needed, use explicitly configured executors or frameworks.

## 12. Costs and Performance Limitations

Parallel streams introduce extra overhead:
- Splitting the source into partitions.
- Creating and scheduling tasks.
- Synchronizing or combining results.
- Allocating partial containers.
- Moving data across caches and cores.
- Lock or memory bandwidth contention.

If each element performs only a trivial addition, task-splitting overhead can exceed the work itself. For small sources, sequential streams are usually faster.

### 12.1. Amdahl and Sequential Portions

If part of a pipeline must run sequentially, that portion limits overall speedup. For instance, 90% of time may parallelize while the final 10% must write sequentially to a single sink. Adding workers leaves that sequential time intact.

### 12.2. Memory Bandwidth and Allocation

Map pipelines allocating many intermediate objects can become bottlenecked by allocation and garbage collection. Simple operations over huge arrays are sometimes bound by memory bandwidth rather than CPU. Adding threads does not automatically boost throughput.

### 12.3. Measure with Proper Benchmarks

Do not draw conclusions from a single System.nanoTime run. JIT compilation, warmup, GC, CPU frequency scaling, and input data can skew measurements.

Use JMH or an equivalent benchmarking framework:
- Include warmup and multiple measurement iterations.
- Use multiple forks to avoid JVM state bias.
- Compare sequential and parallel on identical data.
- Use data representative in size, distribution, and complexity.
- Track allocation, GC, CPU utilization, and throughput.
- Test key skew or contention cases if the workload exhibits them.

## 13. Java 17: Safe Pipeline Example

The following example uses an Order record, independent filter and map operations, and then sums and groups revenue. Results are produced via terminal operations instead of mutating external collections.

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class ParallelStreamSafety {
    record Order(
        String id,
        String storeId,
        String status,
        long amountInCents
    ) {
        boolean isPaid() {
            return "PAID".equals(status);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-1", "S-01", "PAID", 1200),
            new Order("O-2", "S-01", "PENDING", 800),
            new Order("O-3", "S-02", "PAID", 2500),
            new Order("O-4", "S-02", "PAID", 500)
        );

        long totalPaid = orders.parallelStream()
            .filter(Order::isPaid)
            .mapToLong(Order::amountInCents)
            .sum();

        Map<String, Long> totalsByStore =
            orders.parallelStream()
                .filter(Order::isPaid)
                .collect(Collectors.groupingBy(
                    Order::storeId,
                    Collectors.summingLong(Order::amountInCents)
                ));

        ConcurrentMap<String, Long> countsByStatus =
            orders.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                    Order::status,
                    Collectors.counting()
                ));

        List<String> paidOrderIds = orders.parallelStream()
            .filter(Order::isPaid)
            .map(Order::id)
            .toList();

        System.out.println("totalPaid=" + totalPaid);
        System.out.println("totalsByStore=" + totalsByStore);
        System.out.println("countsByStatus=" + countsByStatus);
        System.out.println("paidOrderIds=" + paidOrderIds);
    }
}
~~~

A possible output:

~~~text
totalPaid=4200
totalsByStore={S-01=1200, S-02=3000}
countsByStatus={PAID=3, PENDING=1}
paidOrderIds=[O-1, O-3, O-4]
~~~

Map print order is not guaranteed. The List built from an ordered source via toList() preserves encounter order per the stream contract. With unordered sources or unordered(), do not rely on that order.

### 13.1. Conditions Satisfied by This Example

- Predicate isPaid only reads Order status.
- mapToLong only reads amountInCents.
- No lambda modifies the source collection.
- sum is an aggregation with valid identity and combiner.
- groupingBy creates partial containers and merges them.
- groupingByConcurrent is used for status counts when encounter order is unneeded.
- Results are collected from the pipeline rather than written to a shared ArrayList.

The example uses long for amounts in cents. Production systems must bound totals to prevent overflow; if values can exceed `long` range, choose a different type or aggregation strategy.

## 14. Exception Handling and Cancellation

Parallel streams are not transactions. If a lambda throws an exception:
- The terminal operation may terminate with an exception.
- Some other tasks may have already started or partially completed work.
- Side effects already performed do not roll back automatically.
- Do not assume all workers stop instantaneously.

Therefore, do not place irreversible side effects in a parallel pipeline without idempotency, transactions, or compensation mechanisms.

When deadline cancellation, per-task control, concurrency limits, or individual completion tracking are needed, ExecutorService, CompletableFuture, or reactive pipelines are often more suitable.

## 15. Checklist Before Enabling Parallel

| Question | Condition to meet |
| --- | --- |
| Does the source partition efficiently? | Spliterator splits evenly |
| Do lambdas modify the source? | No |
| Do lambdas hold shared mutable state? | No, or managed via an explicit contract |
| Do results depend on order? | If yes, preserve order and use appropriate operations |
| Is reduce associative with a valid identity? | Yes |
| Are accumulator and combiner compatible? | Yes |
| Are mutable results built via collect? | Yes |
| Is there blocking I/O? | Avoid common pool or bound with an appropriate mechanism |
| Is the workload large enough? | Expected gains exceed overhead |
| Are there representative benchmarks? | Sequential and parallel compared |
| Are there irreversible side effects? | Protected by idempotency/transactions or moved out of pipeline |

## 16. Common Design Mistakes

| Symptom | Root cause | Resolution |
| --- | --- | --- |
| Undercounted results | Multiple workers incrementing shared mutable variable | Use count or a collector |
| Missing list elements or errors | Multiple workers concurrently adding to ArrayList | Use collect/toList |
| Wrong sum under parallel execution | Reduce uses non-associative operation or wrong identity | Verify algebraic contract |
| Duplicated string contents | Mutable StringBuilder used in reduce | Use collect or joining |
| Output changes order | forEach used on parallel stream | Use forEachOrdered if genuinely needed |
| CPU throughput does not scale | Source splits poorly or operations are too tiny | Change source/partitioning or stay sequential |
| System-wide latency spikes | Blocking tasks occupy common pool | Separate I/O from parallel streams |
| Heavy task contention | Nested parallel streams or multiple concurrent pipelines | Choose one parallelism layer, bound executors |
| Slight double discrepancies | Floating-point addition order changed | Tolerance, BigDecimal, or deterministic algorithm |
| Side effects ran despite pipeline failure | Parallel streams lack rollback | Transactions, idempotency, or separate side effects |

## 17. Practice Exercise

A Java application reads 2 million Orders from memory. Each Order has orderId, storeId, status, and amountInCents. Requirements are to sum paid revenue by store and collect a list of valid orderIds.

A developer writes:

~~~java
List<String> paidIds = new ArrayList<>();
Map<String, Long> totals = new HashMap<>();

orders.parallelStream()
    .filter(order -> {
        if ("PAID".equals(order.status())) {
            paidIds.add(order.orderId());
            return true;
        }
        return false;
    })
    .forEach(order ->
        totals.merge(
            order.storeId(),
            order.amountInCents(),
            Long::sum
        )
    );
~~~

Answer:

1. Point out the race conditions in the code snippet.
2. Rewrite the pipeline to produce paidIds using a collector.
3. Rewrite the totals calculation using groupingBy and summingLong.
4. If orderId order is not needed, which collector could be considered?
5. If amountInCents totals could exceed long, what must change?
6. If each record had to call a blocking verification API, would parallel stream still be appropriate?
7. Explain why using AtomicLong for totals is not necessarily optimal.
8. If logs must be printed in encounter order, which operation should be used and what is the trade-off?
9. For subtraction, can parallel reduce be used similarly to sum? Explain.
10. Propose a benchmark to compare sequential and parallel for this workload.

### Reference Solutions

- paidIds is a shared ArrayList; totals is a shared HashMap. Both are mutated concurrently by multiple workers.
- Use filter/map/toList to build the ID list.
- Use groupingBy(Order::storeId, summingLong(...)) to compute store totals.
- groupingByConcurrent suits cases where encounter order is unneeded and downstream collectors have compatible semantics.
- Check for overflow; use BigInteger or BigDecimal if long range is insufficient.
- Blocking APIs can occupy the common pool; use bounded executors or asynchronous APIs instead.
- AtomicLong avoids lost updates, yet introduces contention and is unnecessary when reductions exist.
- forEachOrdered preserves encounter order, but can reduce parallelism.
- Subtraction is not associative, so parallel reduce cannot be used arbitrarily.
- Benchmarks require warmup, multiple iterations, realistic data, identical JVM settings, and tracking allocation/GC.

## 18. Key Takeaways

- Parallel streams split the source into partitions, process chunks, and combine results.
- Lambdas must be non-interfering and stateless to avoid races and scheduling-dependent results.
- Never modify the source or shared mutable collections inside a pipeline.
- Reduce requires associativity, a valid identity, and accumulator/combiner compatibility.
- Mutable reductions should use collect; Collector defines container creation, accumulation, and merging.
- CONCURRENT and UNORDERED are contracts, not speed flags to flip on blindly.
- forEach does not guarantee encounter order; forEachOrdered can reduce parallel gains.
- Stateful operations such as sorted and distinct may require coordination or buffering.
- Parallel streams fit evenly splittable CPU-bound work better; blocking I/O needs explicitly managed concurrency.
- Common ForkJoinPool is a shared resource; nested parallelism and blocking can cause contention.
- Measure with warmed-up benchmarks on representative workloads before deciding.

When switching a Java pipeline to parallel, verify **whether the source splits well, whether each transformation is independent, whether aggregations combine validly, and whether ordering is part of the result**. Only when those conditions hold will parallel streams both preserve semantics and have a chance to improve performance.

# Reduce, Collect, and Requirements for Correct Result Combination

## 1. Why Does Dataflow Need reduce and collect?

In **Dataflow Programming**, data flows through operators in a graph. Many pipelines do not stop at transforming individual records, but must aggregate multiple records into a single result: computing total revenue, counting orders, finding a maximum value, grouping events by customer, or building a result structure to write to a sink.

Two key operations in the Java Stream API are:

- **reduce:** combines multiple elements into one aggregated value using an operation.
- **collect:** accumulates multiple elements into a result container such as a List, Set, Map, or custom structure.

When a stream runs sequentially, an arbitrarily written combining function often appears to produce the right result. When a stream runs in parallel, the runtime splits data into chunks, processes each chunk, and combines intermediate results. If the operation fails to satisfy combination laws, results can depend on partitioning and combination order.

```mermaid
flowchart TB
    I["Input stream"] --> S["Split into partitions"]
    S --> P1["Partial reduction 1"]
    S --> P2["Partial reduction 2"]
    S --> P3["Partial reduction 3"]
    P1 --> C["Combine partial results"]
    P2 --> C
    P3 --> C
    C --> O["Final result"]
```

Therefore, when designing a reduction, the critical question is: **can the data be split into arbitrary groups, aggregated per group, and combined while preserving exact meaning?**

## 2. Where Do reduce and collect Differ?

| Criterion | reduce | collect |
| --- | --- | --- |
| Purpose | Produce a single aggregated value. | Accumulate elements into a container. |
| Result | A value or Optional. | A container or result after finisher. |
| Processing | Identity, accumulator, combiner. | Supplier, accumulator, combiner, finisher. |
| Typical use cases | Sum, min, max, product, combining immutable values. | List, Set, Map, grouping, multi-field statistics. |
| Mutable result | Unsuitable for mutating the identity inside reduce. | Designed for mutable reduction via separate containers. |
| Parallel | Requires a valid, associative combining operation. | Requires supplier/accumulator/combiner adhering to the Collector contract. |

Practical rule of thumb:

- If the result is a scalar or an immutable value, consider reduce or specialized operations like sum/min/max.
- If you need to build a List, Map, Set, or mutable object, use collect.
- If multiple statistics are needed from a single traversal, use a Collector or collector composition.

## 3. Combining Operations and Associativity

A binary operation denoted $\oplus$ is associative if:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

For example, non-overflowing integer addition:

\[
(2+3)+4=2+(3+4)=9
\]

Because of associativity, the runtime can group elements freely:

```text
Sequential:
  ((2 + 3) + 4) + 5 = 14

Parallel:
  left  = 2 + 3 = 5
  right = 4 + 5 = 9
  final = 5 + 9 = 14
```

Subtraction is not associative:

\[
(10-3)-2=5
\]

\[
10-(3-2)=9
\]

Different parenthesizations yield different results. If the runtime splits partitions and combines partial results via subtraction, the outcome can differ from sequential execution.

### 3.1. Associative Does Not Mean Commutative

A **commutative** operation satisfies:

\[
a\oplus b=b\oplus a
\]

Integer addition is typically both associative and commutative. String concatenation is associative:

\[
("a"+"b")+"c"="a"+("b"+"c")
\]

but not commutative because "ab" differs from "ba".

This distinction matters:

- **Associativity** permits changing grouping/parenthesization when partitioning data.
- **Commutativity** permits reordering groups without changing the result.

A reduction can be associative without being commutative, provided the runtime preserves encounter order per contract. If a stream is unordered or a distributed system merges results in arbitrary order, the operation must tolerate reordering or carry sequence/order metadata.

### 3.2. Identity (Identity Element)

An identity element $e$ for operation $\oplus$ must satisfy:

\[
e\oplus a=a\quad\text{and}\quad a\oplus e=a
\]

Examples:

| Operation | Identity |
| --- | --- |
| Addition | 0 |
| Multiplication | 1 |
| String concatenation | Empty string |
| Set union | Empty set |
| Minimum over a bounded domain | Maximum value of the domain, if properly defined |

The identity must match the exact combining operation used. Using 1 as identity for addition or 0 as identity for multiplication corrupts the result.

### 3.3. Which Laws Must a Reduction Satisfy?

To split data and merge safely, we need:

1. Associative accumulator/combiner operations.
2. An identity that is genuinely neutral under the combining operation.
3. If reordering can occur, the operation must be commutative or an ordering contract must be maintained.
4. The operation must not depend on external state that varies with invocation order.
5. Processing the same element must not trigger unintended repeated side effects.

## 4. Overloads of Stream.reduce

The Java Stream API provides three main forms:

### 4.1. reduce(identity, accumulator)

```java
int total = List.of(2, 3, 4)
        .stream()
        .reduce(0, Integer::sum);
```

- Identity is 0.
- The accumulator combines the current value with the next element.
- The result always yields at least the identity value, even for an empty stream.

With parallel streams, the accumulator must be associative, stateless, and non-interfering; the identity must be a true identity for the operation.

### 4.2. reduce(accumulator)

```java
Optional<Integer> maximum = List.of(7, 2, 9, 4)
        .parallelStream()
        .reduce(Integer::max);
```

No identity is supplied. An empty stream returns Optional.empty(); a non-empty stream returns an Optional holding the result. The accumulator must still be associative, stateless, and non-interfering.

### 4.3. reduce(identity, accumulator, combiner)

```java
int totalLength = List.of("data", "flow", "java")
        .parallelStream()
        .reduce(
                0,
                (partial, word) -> partial + word.length(),
                Integer::sum
        );
```

Three parameters:

- **identity:** starting value for each reduction and the identity of the combiner.
- **accumulator:** incorporates an input element into an intermediate result.
- **combiner:** merges two intermediate results into one.

In addition to associativity of the accumulator and combiner, accumulator and combiner must be compatible. For any identity-compatible value $u$ and input $t$, combining $u$ with the result of accumulating $t$ onto identity must equal applying accumulator directly to $u$ and $t$:

\[
combiner(u, accumulator(identity,t))=accumulator(u,t)
\]

This condition ensures that computing per partition yields the same result as processing inputs sequentially.

### 4.4. String Concatenation Example

String concatenation is associative and the empty string is its identity:

```java
String joined = List.of("data", "flow", "java")
        .parallelStream()
        .reduce("", String::concat, String::concat);
```

If the stream has encounter order and the reduction preserves order, the result is **dataflowjava**. However, concatenating strings via reduce allocates many intermediate objects and can incur copying overhead. For joining strings, prefer:

```java
String joined = List.of("data", "flow", "java")
        .stream()
        .collect(java.util.stream.Collectors.joining());
```

Specialized collectors express intent more clearly and give the runtime better optimization opportunities.

## 5. Why Subtraction Breaks Parallel reduce

Consider:

```java
int result = List.of(10, 3, 2)
        .parallelStream()
        .reduce(0, (left, right) -> left - right);
```

Subtraction violates two conditions:

- 0 is not a two-sided identity for subtraction: $0 - 10$ differs from $10$.
- Subtraction is not associative.

Thus, the result is not guaranteed to match sequential execution. A runtime can partition the list differently, leading to different combinations.

Do not "fix" this by increasing parallelism, changing thread pools, or running multiple times to pick a desired output. Fix the operation or change the algorithm.

If the business requirement is a signed sum, use addition:

```java
int net = amounts.parallelStream()
        .reduce(0, Integer::sum);
```

If an ordered expression like sequential subtraction must be computed, use a sequential stream or design an algorithm with an appropriate state/sequence representation. Never assume every operation can be distributed arbitrarily.

## 6. Overflow and Practical Arithmetic

Java integer addition overflows modulo $2^{32}$ for `int` or $2^{64}$ for `long`. At the bit-pattern level, wrap-around addition remains associative. However, the result loses business arithmetic validity if the sum exceeds the representable range.

Example:

```java
long total = amounts.stream()
        .mapToLong(Long::longValue)
        .sum();
```

If the sum can exceed `long` limits, use BigInteger or check data bounds. Note that Math.addExact may throw ArithmeticException under one intermediate grouping order yet not under another, even if the final mathematical sum fits in `long`. If using parallel reductions, exception behavior must also be explicitly designed and tested.

### 6.1. Floating-Point Is Not Strictly Associative

Floating-point numbers have finite precision. Therefore:

\[
(a+b)+c
\]

can differ from:

\[
a+(b+c)
\]

due to step-by-step rounding. A parallel sum can differ by a few bits from a sequential sum on the exact same data.

For telemetry or machine learning, small differences may be acceptable within a tolerance. For currency, use integer minor units (such as cents) or BigDecimal with explicit scale/rounding policies. Do not use double for monetary amounts requiring exact decimal precision.

## 7. Mutable Reduction: Why Not Use reduce to Build a List?

A common mistake is using reduce with a mutable ArrayList:

```java
List<String> names = words.parallelStream().reduce(
        new ArrayList<>(),
        (list, word) -> {
            list.add(word);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
```

This code violates the meaning of identity in reduce. The passed-in identity is a single concrete object, not a supplier creating a fresh container per partition. When the accumulator mutates that object, parallel branches can reference or modify the same container concurrently. Results can be corrupted, implementation-dependent, or hit race conditions.

Even if it appears to work sequentially, it is not a valid mutable reduction for parallel streams.

### 7.1. Use collect to Accumulate into Containers

```java
List<String> names = words.parallelStream().collect(
        ArrayList::new,
        ArrayList::add,
        ArrayList::addAll
);
```

Here:

- Supplier creates a new container for each reduction region as needed.
- Accumulator adds one element to the corresponding container.
- Combiner merges partial containers.

The runtime manages intermediate containers and merges them according to the Collector contract. This is the right pattern for mutable reductions.

### 7.2. collect Does Not Mean Every Accumulator Runs Concurrently on One Container

For an ordinary collector without the CONCURRENT characteristic, the runtime can create multiple independent containers and merge them. The accumulator need not be thread-safe if each container is accessed by only one thread at a time per contract.

Only declare CONCURRENT when the accumulator is genuinely safe when multiple threads concurrently update a single result container. Declaring it wrongly introduces race conditions.

## 8. The Collector Contract

A Collector consists of four functions and a set of characteristics:

| Component | Role |
| --- | --- |
| Supplier | Creates a new result container. |
| Accumulator | Adds one input element into a container. |
| Combiner | Merges two partial containers. |
| Finisher | Transforms an intermediate container into the final result. |
| Characteristics | Declares properties such as CONCURRENT, UNORDERED, IDENTITY_FINISH. |

A Collector must satisfy these laws:

### 8.1. Identity Constraint

Combining a partial container with a fresh empty container created by the supplier must be equivalent to that partial container itself.

In other words, the supplier provides a neutral initial state with respect to the combiner. The combiner must not lose data when merged with an empty container.

### 8.2. Associativity Constraint

Splitting inputs into different groups, accumulating each group, and then combining must yield a result equivalent to accumulating all inputs in encounter order when the collector requires preserving order.

For instance, a List collector must preserve encounter order on an ordered stream. Its combiner must append the right container after the left container, not reverse them.

### 8.3. Finisher Constraint

The finisher converts the accumulation type $A$ into the result type $R$. The result after the finisher must be equivalent whether accumulated sequentially or across multiple combined partial containers.

If the IDENTITY_FINISH characteristic is present, the accumulation type and result type are compatible so the finisher can be skipped.

## 9. Collector Characteristics

Java defines three key characteristics:

| Characteristic | Meaning |
| --- | --- |
| IDENTITY_FINISH | The finisher is the identity function and may be skipped. |
| UNORDERED | The collector does not commit to preserving encounter order. |
| CONCURRENT | The accumulator can be called concurrently on the same result container. |

### 9.1. IDENTITY_FINISH

A collector accumulating directly into a List and returning that same List typically has an identity finisher. If the finisher must convert a mutable builder into an immutable result, IDENTITY_FINISH must not be declared.

### 9.2. UNORDERED

A Set collector typically does not guarantee encounter order. With an ordered stream, a collector can still return a Set whose iteration order is unspecified. If business logic requires order, use a List or a structure with an ordering contract.

### 9.3. CONCURRENT

CONCURRENT permits multiple threads to invoke the accumulator on the same result container. In a parallel stream, concurrent reduction is used when the collector has CONCURRENT and either the stream is unordered or the collector is also UNORDERED.

A ConcurrentHashMap or LongAdder can support concurrent accumulation, provided key/value semantics are designed properly. Never mark a plain ArrayList or HashMap as CONCURRENT expecting the runtime to lock automatically.

## 10. Using Built-in Collectors

Java provides many collectors to avoid hand-writing accumulation logic:

```java
long count = events.stream()
        .collect(java.util.stream.Collectors.counting());

Map<String, Long> countByType = events.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Event::type,
                java.util.stream.Collectors.counting()
        ));

Map<String, Long> revenueByCustomer = events.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                Event::customerId,
                java.util.stream.Collectors.summingLong(
                        Event::amountCents
                )
        ));
```

Collector composition such as groupingBy + counting/summingLong clearly expresses the result structure. The runtime manages partial maps and merges them.

### 10.1. groupingBy and groupingByConcurrent

- **groupingBy:** creates a Map grouped by classifier; when running in parallel, partial maps usually need to be merged.
- **groupingByConcurrent:** creates a concurrent map and can use concurrent reduction when stream/collector conditions align.

groupingByConcurrent generally does not preserve encounter order. It can be faster when keys are evenly distributed and concurrent updates are efficient. If one key dominates the input, many threads can contend on the same bucket/value, reducing gains.

### 10.2. toMap and the Merge Function

```java
Map<String, Long> latestVersion = events.stream()
        .collect(java.util.stream.Collectors.toMap(
                Event::customerId,
                Event::version,
                Math::max
        ));
```

The merge function resolves collisions when multiple records share the same key. If the stream is parallel, the merge function must have semantics suitable for merging partial maps. Math.max is associative and commutative, making it suitable for keeping the highest version.

Avoid merge functions with external side effects or dependence on invocation order.

## 11. Writing a Custom Collector

Example creating a collector that computes count, sum, and maximum in one pass:

```java
import java.util.stream.Collector;

record Metrics(long count, long sum, long max) {}

final class MetricsAccumulator {
    long count;
    long sum;
    long max = Long.MIN_VALUE;

    void add(long value) {
        count++;
        sum += value;
        max = Math.max(max, value);
    }

    MetricsAccumulator combine(MetricsAccumulator other) {
        count += other.count;
        sum += other.sum;
        max = Math.max(max, other.max);
        return this;
    }

    Metrics finish() {
        return new Metrics(count, sum, count == 0 ? 0 : max);
    }
}

Collector<Long, MetricsAccumulator, Metrics> metricsCollector =
        Collector.of(
                MetricsAccumulator::new,
                MetricsAccumulator::add,
                MetricsAccumulator::combine,
                MetricsAccumulator::finish
        );
```

This collector uses a private mutable accumulator per partial reduction. The combiner merges count, sum, and max via their respective operations. The finisher constructs the final Metrics result.

### 11.1. Handling Empty Streams

In the example above, max defaults to 0 when there are no elements. This convention is only valid if the business domain accepts 0 as a default. If "no data" must be distinguished from "maximum equals 0", return OptionalLong or track a hasValue flag.

### 11.2. Sum Overflow

The accumulator above uses long with wrap-around addition. If business values can exceed Long.MAX_VALUE, replace sum with BigInteger or check overflow per contract. If exact checking is required, define exception behavior clearly under parallel execution.

### 11.3. Do Not Declare CONCURRENT Arbitrarily

The collector above does not declare CONCURRENT. Each mutable accumulator is used privately and then combined. This design is simpler and usually easier to prove correct than sharing one object across multiple threads.

## 12. Ordered Streams and Unordered Streams

A stream may have an encounter order, such as a List stream. Some sources like HashSet have no guaranteed encounter order. Operations like unordered() drop the ordering requirement to give the runtime more optimization freedom.

| Requirement | Consequence |
| --- | --- |
| Preserve encounter order | Combiner/collector must merge in the right order. |
| No order required | Reordering may be permitted if collector semantics support it. |
| Deterministic result required | Avoid depending on scheduling or undetermined tie-breaking. |
| Only commutative aggregate needed | Partial results can be combined in various orders. |

String concatenation is associative but not commutative. List collection must preserve order. Integer addition without overflow is both commutative and associative. Min/max can be associative; if multiple elements tie under the comparator yet differ in identity, choosing a stable specific object requires a tie-breaker.

## 13. Partitioned Reduction in Distributed Dataflow

Reduction concepts apply beyond a single JVM. A distributed engine typically:

1. Splits input into multiple partitions.
2. Computes partial aggregates at workers.
3. Sends partial results to a reducer or target partition.
4. Combines partial results.
5. Writes the final result.

```mermaid
flowchart TB
    S["Distributed input"] --> P["Partition"]
    P --> W1["Worker 1<br/>partial sum"]
    P --> W2["Worker 2<br/>partial sum"]
    P --> W3["Worker 3<br/>partial sum"]
    W1 --> R["Final reducer"]
    W2 --> R
    W3 --> R
    R --> O["Sink"]
```

If the combine operation is associative and the identity is right, the number of workers and partitioning scheme do not alter the logical result (within the chosen arithmetic domain). Otherwise, results can vary with topology or scheduling.

### 13.1. Map-Side Combine

Workers can aggregate locally before shuffling. For example, 1 million events spanning only 100 customers on a partition: instead of sending 1 million records over the network, the worker can send roughly 100 partial sums.

This reduces network traffic and downstream record counts. It is only safe when partial aggregates can combine accurately without discarding information needed by later steps.

### 13.2. Hot Keys in Reduction

If one key accounts for most of the data, that key's reducer can become a bottleneck. For sums/counts, local pre-aggregation or salting followed by merging can help. For state requiring strict sequentiality such as an account balance ledger, you cannot split arbitrarily without an invariant-preserving protocol.

### 13.3. Exactly-Once and Reduction State

Associativity guarantees mathematical combination correctness; it does not by itself prevent an event from being processed twice. Distributed reductions still require checkpoints, offset coordination, idempotent sinks, or transactions to handle replays and duplicates.

## 14. Multi-Field Reduction and Structured Combination

When multiple statistics are needed, avoid creating multiple pipelines traversing the same stream if they can be gathered in a single accumulator:

```java
record Order(long amountCents, long itemCount) {}
record OrderSummary(long revenueCents, long items, long orders) {}

final class OrderAccumulator {
    long revenue;
    long items;
    long orders;

    void add(Order order) {
        revenue += order.amountCents();
        items += order.itemCount();
        orders++;
    }

    OrderAccumulator combine(OrderAccumulator other) {
        revenue += other.revenue;
        items += other.items;
        orders += other.orders;
        return this;
    }

    OrderSummary finish() {
        return new OrderSummary(revenue, items, orders);
    }
}
```

Each field has its own combining rule:

- Revenue: addition.
- Items: addition.
- Orders: addition.

The combiner merges each field accordingly. If one field is an average, do not merge two averages by adding and dividing by two. Keep sum and count and compute the average in the finisher:

\[
average=\frac{sum}{count}
\]

During combination, add sum and count; compute the final average only after all partial results are merged.

## 15. Average, Variance, and Statistics Requiring Sufficient State

### 15.1. Average

Two averages cannot be combined by taking their simple mean if the two groups differ in size.

Example:

- Group A has 2 elements, average 10.
- Group B has 8 elements, average 20.

The mean of the two averages is 15, whereas the average of all 10 elements is:

\[
\frac{2\times10+8\times20}{10}=18
\]

Proper partial state must hold `(sum, count)`, the combiner adds both fields, and the finisher computes `sum/count`.

### 15.2. Variance

Variance must not be combined by averaging partial variances while ignoring count and mean. Online/mergeable algorithms like Welford's with state `(count, mean, M2)` and the corresponding combination formula can be used. When numerical precision matters, test rounding error and use suitable numeric types.

### 15.3. Median and Percentiles

Exact median/percentiles do not have a simple scalar partial state combinable by addition. They may require retaining sorted data, order-statistic structures, or approximate sketches like t-digest/KLL with explicit error contracts.

Never average per-partition medians to derive a global median.

## 16. Side Effects, Statelessness, and Non-Interference

Accumulators and combiners used in parallel reductions must be stateless in the sense of not depending on external state mutated by other invocations, and non-interfering with the stream's data source.

Avoid:

- Writing to unsynchronized static counters.
- Calling external APIs from accumulators.
- Mutating the source collection while the stream is traversing it.
- Depending on thread execution order.
- Using random values or current time when results must be deterministic.

If side effects are needed, place them in a sink/consumer step with an explicit delivery contract. Reduction should express data combination, not trigger out-of-band actions.

## 17. Performance and Choosing Parallelism

Parallel streams are not automatically faster than sequential streams. Task splitting, combining, boxing, contention, and memory allocation costs can exceed the work saved.

Consider:

- Whether the element count is large enough.
- Whether per-element work is heavy enough.
- Whether the Spliterator splits inputs evenly.
- Whether the combiner is cheap.
- Whether key distributions are skewed.
- Whether the collector has contention on hot keys.
- Whether there is blocking I/O in the pipeline.
- Whether the common ForkJoinPool is shared with other workloads.

### 17.1. Primitive Streams

When processing numbers, IntStream, LongStream, or DoubleStream can avoid boxing:

```java
long total = events.parallelStream()
        .mapToLong(Event::amountCents)
        .sum();
```

This is usually clearer and more efficient than reducing over `Stream<Long>` when only a sum is needed.

### 17.2. Combiner Cost

If a combiner must copy the entire container on every merge, cost can escalate rapidly. Prefer combining in-place into one partial container if the contract permits. For Lists, `left.addAll(right)` usually avoids allocating a third list.

### 17.3. Skew and Partition Imbalance

If one partition holds 90% of records, other workers finish early and wait on the heavy partition. Repartitioning, salting, or local combining may be needed. However, do not break key/order contracts solely to balance counts.

## 18. Complete Java 17 Example: Proper reduce and collect

The following example demonstrates totals, grouping, mutable collections, and a custom collector. Written in Java 17, saved as **ReduceCollectDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class ReduceCollectDemo {
    record Payment(String customerId, long amountCents) {}

    record Summary(long count, long totalCents, long maxCents) {}

    static final class SummaryAccumulator {
        private long count;
        private long total;
        private long max = Long.MIN_VALUE;

        void add(Payment payment) {
            count++;
            total += payment.amountCents();
            max = Math.max(max, payment.amountCents());
        }

        SummaryAccumulator combine(SummaryAccumulator other) {
            count += other.count;
            total += other.total;
            max = Math.max(max, other.max);
            return this;
        }

        Summary finish() {
            return new Summary(count, total, count == 0 ? 0 : max);
        }
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
                new Payment("c-1", 1_000),
                new Payment("c-2", 2_500),
                new Payment("c-1", 3_000),
                new Payment("c-3", 500)
        );

        long total = payments.parallelStream()
                .mapToLong(Payment::amountCents)
                .sum();

        Map<String, Long> totalsByCustomer = payments.parallelStream()
                .collect(Collectors.groupingBy(
                        Payment::customerId,
                        Collectors.summingLong(Payment::amountCents)
                ));

        List<Payment> copied = payments.parallelStream().collect(
                ArrayList::new,
                ArrayList::add,
                ArrayList::addAll
        );

        Collector<Payment, SummaryAccumulator, Summary> summaryCollector =
                Collector.of(
                        SummaryAccumulator::new,
                        SummaryAccumulator::add,
                        SummaryAccumulator::combine,
                        SummaryAccumulator::finish
                );

        Summary summary = payments.parallelStream()
                .collect(summaryCollector);

        System.out.println("total = " + total);
        System.out.println("totalsByCustomer = " + totalsByCustomer);
        System.out.println("copied size = " + copied.size());
        System.out.println("summary = " + summary);
    }
}
```

Logical result:

```text
total = 7000
totalsByCustomer:
  c-1 = 4000
  c-2 = 2500
  c-3 = 500
copied size = 4
summary = Summary(count=4, totalCents=7000, maxCents=3000)
```

The Map may print in different orders because groupingBy does not guarantee map iteration order. Values per key remain identical.

## 19. Testing Reduction Correctness

Do not test only with a small sequential input. Verify the properties of the combining operation.

### 19.1. Checking Identity

For many values $a$:

\[
combine(identity,a)=a
\]

and:

\[
combine(a,identity)=a
\]

### 19.2. Checking Associativity

Generate three values $a$, $b$, $c$ and compare:

\[
combine(combine(a,b),c)
\]

with:

\[
combine(a,combine(b,c))
\]

If results are mutable objects, compare logical values rather than object identity/references.

### 19.3. Checking Partition Invariance

Split the same input in multiple ways:

- Single partition.
- Two partitions.
- Multiple partitions of skewed sizes.
- Empty partition.
- Different combination orders if the contract allows.

The final result must be equivalent under the published semantics.

### 19.4. Checking Empty Inputs and Duplicates

Test empty streams, single elements, many duplicates, nulls if permitted by the schema, and boundary values. For collectors, verify the supplier creates independent containers and the combiner never loses data.

### 19.5. Checking Floating-Point with Tolerance

If calculations use double, do not compare with `==` when results can differ due to rounding. Use domain-appropriate absolute/relative tolerances, or switch representations if high precision is required.

## 20. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using subtraction in parallel reduce | Result depends on grouping. | Use an associative operation or keep sequential processing. |
| Choosing the wrong identity | Result is skewed even on small inputs. | Verify two-sided identity. |
| Using a mutable identity with reduce | Partial reductions may share and mutate the same object. | Use collect with a supplier creating separate containers. |
| Combiner incompatible with accumulator | Sequential and parallel produce different results. | Verify the compatibility law of three-argument reduce. |
| Treating associative as commutative | Reordering can change the result. | Define an ordering contract or require commutativity. |
| Summing doubles and expecting bitwise equality | Results differ due to rounding. | Tolerance, fixed-point, or appropriate BigDecimal. |
| Computing average from partial averages | Groups of different sizes get weighted wrongly. | Keep sum and count, then divide in the finisher. |
| Declaring CONCURRENT on non-thread-safe containers | Race conditions and data loss. | Declare only when the accumulator is concurrently safe. |
| Using a merge function with side effects | Result depends on scheduling. | Use a pure, associative merge function. |
| Assuming groupingByConcurrent is always faster | Hot keys cause contention. | Measure key distribution and compare empirically. |
| Not testing empty streams | Default values may mislead callers. | Use Optional or explicit empty conventions. |
| Using long sum when overflow is possible | Wrap-around produces business errors. | BigInteger or range checks. |

## 21. Workflow for Designing reduce/collect

### Step 1 — Identify the Required Result

Is it a scalar, Optional, List, Set, Map, or statistics object? If a mutable container is needed, prefer collect.

### Step 2 — Define Partial State

Identify the minimum information needed to merge partial results. Average needs sum and count; variance needs sufficient statistical state to merge; exact median needs appropriate data/structures.

### Step 3 — Choose Identity and Combine

Write out identity, accumulator, and combiner explicitly. Verify two-sided identity and associativity. If ordering can vary, require commutativity or preserve order.

### Step 4 — Choose the Appropriate API

Use specialized sum/min/max when suitable; reduce for immutable values; collect for mutable containers; custom Collector for structured accumulators.

### Step 5 — Determine Concurrency Characteristics

Only use CONCURRENT when both container and accumulator are thread-safe concurrently. Use UNORDERED when results do not depend on encounter order. Use IDENTITY_FINISH when the finisher truly is identity.

### Step 6 — Consider Arithmetic and Domain

Check overflow, floating-point rounding, currency scale/rounding, nulls, and empty inputs.

### Step 7 — Assess Partitions/Skew

Estimate partition count, key count, heavy hitters, and combine cost. For keyed aggregations, inspect for hot keys before increasing parallelism.

### Step 8 — Test Laws and Execution Modes

Test identity, associativity, compatibility, empty inputs, and multiple partitioning schemes. Compare sequential/parallel by semantics rather than relying on a single run.

### Step 9 — Measure Performance

Measure throughput, latency, allocation, contention, and combine cost. Enable parallel streams only when gains exceed overhead.

## 22. Self-Assessment Exercises

**Exercise A — Identity.** What is the identity of multiplication? Why is 0 unsuitable?

**Hint:** Identity is 1 because $1 \times a = a \times 1 = a$. Multiplying by 0 always yields 0.

**Exercise B — Associativity.** Can subtraction be used as a combiner in parallel reduce? Explain.

**Hint:** No. $(a-b)-c$ differs from $a-(b-c)$, and subtraction has no valid two-sided identity.

**Exercise C — Commutativity.** String concatenation is associative, but is it commutative? What does this imply?

**Hint:** Associative but not commutative. Grouping can change, yet element order must not be altered arbitrarily if encounter order must be preserved.

**Exercise D — Mutable reduction.** Why is `reduce(new ArrayList<>(), accumulator, combiner)` to collect a List a contract violation?

**Hint:** The identity is a single mutable object, not a supplier creating new containers for each partial reduction. Use collect.

**Exercise E — Average.** Two partitions have average 10 with count 2 and average 20 with count 8. What is the overall average?

**Hint:** $(10 \times 2 + 20 \times 8) / 10 = 18$; combine sum/count.

**Exercise F — Collector characteristic.** When can CONCURRENT be declared?

**Hint:** When the accumulator is safe if multiple threads concurrently update the same result container and stream/collector concurrent-reduction conditions are met.

**Exercise G — Floating-point.** Why can a parallel sum of doubles differ from a sequential sum?

**Hint:** Floating-point rounding makes addition not strictly associative; different groupings can round differently.

**Exercise H — Distributed aggregate.** One key accounts for 90% of records. Why can the keyed reducer become a bottleneck and what technique helps for sum?

**Hint:** Most records land on one partition. Local pre-aggregation or salting followed by merging partial sums can reduce load, if semantics permit.

## 23. Key Takeaways

**Reduce** combines multiple elements into one value; **collect** accumulates elements into a container. Parallel reduction is only valid when identity, accumulator, combiner, and compatibility satisfy the contract. Associativity permits changing grouping; commutativity is what permits reordering.

Never use reduce to mutate a List/Map. Use collect with a supplier creating separate containers, an accumulator updating the container, and a combiner merging partial results. When writing a custom Collector, only declare CONCURRENT/UNORDERED/IDENTITY_FINISH if those properties are genuinely satisfied. For averages, variance, floating-point values, overflow, and hot keys, preserve sufficient partial state and verify exact semantics before enabling parallel execution.

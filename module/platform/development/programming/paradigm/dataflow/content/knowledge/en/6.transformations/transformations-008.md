# Accumulating with `fold`, `reduce`, and `aggregate`

In **dataflow** programming, many transformations process each input element independently, such as converting currency with `map` or dropping invalid transactions with `filter`. However, some results can only be produced after **accumulating information across multiple elements**: calculating total revenue, counting visits, finding a maximum price, computing an average, or summarizing metrics per customer and time window.

Three common terms are **`fold`**, **`reduce`**, and **`aggregate`**. All three combine multiple inputs into state or a result, yet they differ in **initial value**, **update mechanism**, **how partial results are combined**, **grouping unit**, and **emission timing**. This lesson belongs to the **Transformations** chapter of the **DATAFLOW_PROGRAMMING** module, connecting directly to pipeline design, dependency graphs, scheduling, backpressure, distributed processing, and implementations with Java, `CompletableFuture`, or Reactive Streams.

## 1. What Is Accumulation?

Suppose we have valid payments:

```text
100, 200, 300 (thousand VND)
```

`map(x -> x * 1.1)` produces a separate output for each element. Computing the **sum**, by contrast, requires remembering an intermediate result:

```text
Initial state: 0
Receive 100: 0   + 100 = 100
Receive 200: 100 + 200 = 300
Receive 300: 300 + 300 = 600
Result: 600 (thousand VND)
```

An accumulation node can be modeled as:

```text
state_0 = initialState
state_(i+1) = accumulate(state_i, item_i)
result = finish(state_final)
```

Here, `state` is the **accumulated state**; `accumulate` updates state from a new element; `finish` turns the state into the published output. `finish` may be the identity function (e.g., returning the sum) or compute an average from sum and count.

```mermaid
flowchart LR
    A["Data source"] --> B["Filter / normalize"]
    B --> C["Accumulate state"]
    C --> D["Emit result"]
    E["Initial value"] -.-> C
```

**Important distinction:** an accumulation node is a *stateful transformation* because it retains information from prior elements. Data may arrive continuously, yet the **final result** is meaningful only when the accumulation scope is known to be complete: end of list, end of batch, closed time window, or a predefined trigger condition.

## 2. `fold`: Traversing Sequentially with an Initial State

**`fold`** typically takes three components: an initial value `z`, an input sequence `x1, x2, …, xn`, and a state-update function `f`:

\[
\operatorname{foldLeft}(z,[x_1,\ldots,x_n],f)
=f(\ldots f(f(z,x_1),x_2)\ldots,x_n)
\]

A `foldLeft` processes elements in a defined order. The type of the accumulated state **may differ** from the input element type: for instance, turning a list of `Order`s into a `Report` containing total amount, order count, and seen customers.

### Example

```text
foldLeft(
    initial = 0,
    items = [100, 200, 300],
    update = (sum, amount) -> sum + amount
)
=> 600
```

For an empty input, `foldLeft(z, [], f)` normally returns `z`. This makes sense when a default value exists, such as 0 for the sum of an empty set. However, not every computation has a business-meaningful initial state: for maximum price on an empty set, defaulting to 0 is wrong if prices can be negative.

### When Does Order Affect the Result?

`foldLeft` works even with **order-dependent** updates. Example:

```text
foldLeft(100, [10, 20], (state, x) -> state - x)
= (100 - 10) - 20
= 70
```

Reversing element order when the update depends on position changes the result. A clear example is building a string left-to-right or processing a sequence of events that must keep strict order. Clearly distinguish an **ordered sequential fold** from a reduction that can be **freely split and recombined**.

### `foldLeft` and `foldRight`

Some languages/libraries offer both `foldLeft` (left-to-right accumulation) and `foldRight` (right-to-left accumulation). If the function is not associative, results can differ:

```text
foldLeft(0,  [1,2,3], subtraction) = ((0 - 1) - 2) - 3 = -6
foldRight(0, [1,2,3], subtraction) = 1 - (2 - (3 - 0)) = 2
```

Libraries do not necessarily share parameter order or function signatures for `foldRight`; always check the API being used.

## 3. `reduce`: Combining Elements into One Result

In common usage, **`reduce`** applies a binary operator to combine multiple elements into a single value:

```text
reduce([100, 200, 300], sum)
=> sum(sum(100, 200), 300)
=> 600
```

Unlike `fold`, many `reduce` APIs **do not require an initial value** and start from the first element. On empty input, that kind of `reduce` has no result and typically returns `Optional.empty()`, an optional value, or an error depending on the API contract.

However, API names are not absolute: Java Streams also offers `reduce(identity, accumulator)`, which takes an initial value similar to fold. Some frameworks define stateful `reduce` on streams that emits updated results after every element. Always rely on the **contract of the specific operator**.

### Comparing Semantics

| Aspect | `fold` | `reduce` | `aggregate` |
| --- | --- | --- | --- |
| Core idea | Accumulate from an initial state | Combine elements/results | Summarize over a scope, often with rich state |
| Initial value | Usually present | Optional (may or may not exist) | Usually has an initializer or empty state |
| State type | Can differ from input type | Often same as input type in simple reduce | Can be a dedicated structure |
| Ordering | Sequential fold typically defines order | Depends on API and partitioning | Depends on operator, key, window, and runtime |
| Split for parallel execution | Not automatically safe if order-dependent | Safe when merge obeys required laws | Can design `add` and `merge` for parallel aggregation |
| Empty input | Usually returns initial state | May return no result or identity | Depends on scope definition and emission rules |
| Example | Build summary report | Find sum, min, max | Per-customer/window summary, multi-metric stats |

The three concepts **overlap**; this table summarizes common usage rather than rigid boundaries across all libraries.

## 4. Associativity and Identity: Foundation of Parallel Reduction

Dataflow can split inputs across multiple workers and then combine local results. For combining not to corrupt results, the merge operation generally needs specific algebraic properties.

### Associativity

A binary operation `combine` is associative if:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

For instance, integer addition (within non-overflow bounds) is associative:

```text
(100 + 200) + 300 = 100 + (200 + 300) = 600
```

Thus, groups can be summed locally and then merged:

```mermaid
flowchart LR
    A["100, 200"] --> B["Worker 1: sum = 300"]
    C["300"] --> D["Worker 2: sum = 300"]
    B --> E["Merge results = 600"]
    D --> E
```

Conversely, subtraction is **not associative**:

```text
(100 - 200) - 300 = -400
100 - (200 - 300) = 200
```

Arbitrarily partitioning and merging via subtraction can produce a different result than the original sequential fold.

### Identity Element

A value `e` is an identity element for `⊕` if:

\[
e\oplus a=a\quad\text{and}\quad a\oplus e=a
\]

Familiar pairs:

| Merge Operation | Identity Element | Notes |
| --- | --- | --- |
| Numeric addition | `0` | Watch for overflow and floating-point rounding |
| Numeric multiplication | `1` | Watch for overflow |
| List concatenation | Empty list `[]` | Preserve order if order is meaningful |
| Set union | Empty set `∅` | Automatically collapses duplicate elements |
| `max` on finite domain | Minimum valid value or optional type | Never pick 0 arbitrarily |

An associative merge operation paired with an identity element forms a **monoid** over the corresponding data domain. This is valuable for distributed reductions because partitions can be computed independently and combined.

### Commutativity Is a Separate Requirement

`a ⊕ b = b ⊕ a` is **commutativity**. When the runtime may reorder partial results, commutativity preserves the result. String concatenation is associative yet **not commutative**: `"ab" + "cd"` differs from `"cd" + "ab"`. Hence, if output requires strict ordering, the runtime must retain original order or carry position metadata to order during merging.

For floating-point numbers, addition can yield slightly different values under regrouping due to rounding. For money, prefer integers in minor units or `BigDecimal` with explicit rounding rules. When bit-for-bit reproducibility is required, control combination order, numeric types, and parallelism policy.

### Mutable State Must Be Managed

A collector may use a mutable list or map to accumulate. In parallel execution, **each partition must have its own state**, merged afterward via a safe combiner function. Never share a single mutable `ArrayList` or `HashMap` as a shared identity across workers unless the API guarantees synchronization. The fact that "the code runs" does not guarantee correctness as thread counts grow.

## 5. `aggregate`: Summarizing State by Group, Key, or Window

The term **`aggregate`** typically refers to a more general aggregation: each input updates a state, and a finishing function converts that state into output. Depending on the framework, the operator may also group by key, split by window, support merging partitioned states, or emit multiple times.

Envision an aggregation with four components:

```text
create()              -> initial state
add(state, item)       -> state after receiving an element
merge(stateA, stateB)  -> merge two per-partition states
finish(state)          -> user-facing result
```

In some APIs, `aggregate` only has `add` and does not support `merge`; then the runtime cannot freely summarize two data slices by merging states. An aggregation intended to run efficiently in distributed mode usually designs an associative `merge`.

### Example: Computing Average via Sum and Count

To compute an average, the state should retain both:

```text
State = (sum, count)
initial = (0, 0)
add((sum, count), x) = (sum + x, count + 1)
merge((s1, c1), (s2, c2)) = (s1 + s2, c1 + c2)
finish((sum, count)) = sum / count, if count > 0
```

Given `[100, 200, 900]`:

| Partition | Elements | Local State |
| --- | --- | --- |
| P1 | `[100, 200]` | `(300, 2)` |
| P2 | `[900]` | `(900, 1)` |
| **Merged** | All | **`(1200, 3)`** |

The right answer is `1200 / 3 = 400`. If each worker sent only its local average and we averaged `150` and `900`, we would get `525` — **wrong because the two groups differ in size**. Accurate distributed aggregation requires merging **sufficient statistics**, such as `(sum, count)`, before dividing.

For an empty set, `(0, 0)` is a valid state, yet division by zero is invalid. `finish` should return an optional type, an empty-result state, or a clearly defined business error—never silently return 0 as if the average were genuinely zero.

### Keyed Aggregation

Suppose each event contains `customerId` and `amountVnd`. We want totals per customer:

```mermaid
flowchart LR
    A["Input transactions"] --> B["Read customerId"]
    B --> C["Partition by key"]
    C --> D["Customer A state"]
    C --> E["Customer B state"]
    C --> F["Other customers' state"]
    D --> G["Aggregated output"]
    E --> G
    F --> G
```

Each key has its own state. Never add customer A's transaction to B's state. In distributed applications, same-key events are typically routed to the same logical partition or locally pre-aggregated and merged by key.

### Windowed Aggregation

An event stream may never terminate. Computing one whole-stream `reduce` waiting for `onComplete` might **never emit a final result**. Streaming therefore usually aggregates over windows:

```text
keyBy(customerId)
  -> window(eventTime, 1 minute)
  -> aggregate(
         create = (0, 0),
         add    = add amount and increment count,
         merge  = add both states,
         finish = compute sum and average
     )
  -> sink
```

This is **pseudocode** describing semantics, not the exact API of a particular library.

Windows may be defined by *processing time*, *event time*, element counts, or activity sessions. With event-time windows, watermarks typically help the runtime decide when to emit window results per policy. Late events may be dropped, routed to a side branch, or update previously emitted results, depending on lateness and trigger settings.

Do not equate **a window closing** with **the entire stream completing**. Windows can continuously close and emit results while the stream remains active.

## 6. Java 17 Example: `reduce` and Stateful Aggregation

Java Streams provides two useful API groups:

- `reduce` combines elements using an operation with a clear contract. In parallel execution, the combiner must satisfy corresponding algebraic laws.
- `collect` uses a `Collector` to accumulate into a structure, typically well suited for `groupingBy`, multi-field statistics, or mutable state with a proper combiner.

The example below uses **immutable state** to avoid sharing mutable state across parallel branches:

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class AggregationDemo {
    record Payment(String region, long amountVnd) {}

    record Stats(long sum, long count) {
        static Stats empty() {
            return new Stats(0L, 0L);
        }

        Stats merge(Stats other) {
            return new Stats(
                sum + other.sum,
                count + other.count
            );
        }

        double average() {
            if (count == 0L) {
                throw new IllegalStateException("No elements");
            }
            return (double) sum / count;
        }
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment("Bac", 100),
            new Payment("Nam", 200),
            new Payment("Bac", 300)
        );

        // Reduce with identity: empty set returns 0.
        long total = payments.stream()
            .map(Payment::amountVnd)
            .reduce(0L, Long::sum);

        // Reduce without identity: empty set returns Optional.empty().
        Optional<Long> largest = payments.stream()
            .map(Payment::amountVnd)
            .reduce(Long::max);

        // Each element becomes Stats(amount, 1); Stats values can merge.
        Stats all = payments.parallelStream()
            .map(p -> new Stats(p.amountVnd(), 1L))
            .reduce(Stats.empty(), Stats::merge);

        // Keyed aggregation by region using groupingBy + reducing downstream.
        Map<String, Stats> byRegion = payments.parallelStream()
            .collect(Collectors.groupingBy(
                Payment::region,
                Collectors.reducing(
                    Stats.empty(),
                    p -> new Stats(p.amountVnd(), 1L),
                    Stats::merge
                )
            ));

        System.out.println("Total: " + total);
        System.out.println("Largest: " + largest);
        System.out.println("All: " + all);
        System.out.println("Average: " + all.average());
        System.out.println("Regions: " + new TreeMap<>(byRegion));
    }
}
```

Output on sample data:

```text
Total: 600
Largest: Optional[300]
All: Stats[sum=600, count=3]
Average: 200.0
Regions: {Bac=Stats[sum=400, count=2], Nam=Stats[sum=200, count=1]}
```

In the example, `Stats::merge` combines two states by adding `sum` and `count`, allowing branch-level merging. `TreeMap` is used solely to display regions in deterministic order; `groupingBy` does not guarantee iteration order of the resulting `Map`.

### Why Is `reduce` with Mutable State Often Error-Prone?

Do not write:

```java
// WRONG example for parallel execution; do not use.
// List<Integer> shared = new ArrayList<>();
// values.parallelStream().reduce(
//     shared,
//     (list, value) -> { list.add(value); return list; },
//     (a, b) -> { a.addAll(b); return a; }
// );
```

The `shared` identity is a mutable object that can be shared across branches; in-place updates violate the stateless reduction contract of `Stream.reduce`. To build lists, use `collect(Collectors.toList())` or an appropriate `Collector`. For additive statistics, use immutable state like `Stats` or a collector whose supplier provides fresh state per partition.

**Arithmetic note:** the example uses `long` for illustration. For values that could exceed `long` limits, check for overflow or use a wider numeric type; for financial transactions, explicitly specify currency units and rounding rules.

### `fold` Equivalent in the Java Streams API

Java does not name the method `fold`, yet the three-argument overload `reduce(identity, accumulator, combiner)` supports an **accumulator state type different** from the input element type:

```java
// Can be placed in main of AggregationDemo above.
Stats folded = payments.stream().reduce(
    Stats.empty(),
    (state, payment) ->
        state.merge(new Stats(payment.amountVnd(), 1L)),
    Stats::merge
);
// folded: Stats[sum=600, count=3]
```

Here:

- **`identity`:** `Stats.empty()` returns the neutral state.
- **`accumulator`:** folds one `Payment` into `Stats`.
- **`combiner`:** merges two `Stats` if the pipeline is split.

For the three-argument overload, accumulator and combiner must be compatible per `Stream.reduce`'s contract; immutable state and an associative merge ensure aggregation behaves identically when switching between sequential and parallel runs.

## 7. `CompletableFuture`: Waiting for Multiple Tasks Before Aggregating

In an asynchronous task DAG, branches can compute values independently. The aggregation node becomes eligible only when all required branches complete. `CompletableFuture.allOf` expresses a **barrier**: waiting for the given futures to finish before processing results.

```mermaid
flowchart LR
    A["Compute branch A"] --> D["allOf"]
    B["Compute branch B"] --> D
    C["Compute branch C"] --> D
    D --> E["reduce / aggregate"]
    E --> F["Result"]
```

Suppose each branch returns a `Long` amount. An aggregation method can use the `Stats` record defined earlier:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

// Placed inside AggregationDemo, using Stats record from earlier example.
static CompletableFuture<Stats> summarize(
    List<CompletableFuture<Long>> branches
) {
    CompletableFuture<Void> ready = CompletableFuture.allOf(
        branches.toArray(new CompletableFuture<?>[0])
    );

    // Function inside runs only when the barrier completes normally.
    return ready.thenApply(ignored ->
        branches.stream()
            .map(CompletableFuture::join)
            .map(value -> new Stats(value, 1L))
            .reduce(Stats.empty(), Stats::merge)
    );
}
```

If any branch completes exceptionally, `allOf` also completes exceptionally and `thenApply` above does not run on the normal path. Define a policy for missing inputs: fail-fast per business rules, retry, supply a fallback, or aggregate only successful branches. **Never silently treat an error as 0**, as that alters the meaning of the aggregation.

With an empty list of branches, `allOf` completes immediately and returns `Stats.empty()`. That works for **sum and count**, while `average()` still must handle `count == 0`. With millions of branches, do not spawn all futures at once; bound concurrency to avoid overloading executors, memory, or downstream systems.

### Why Not Call `join()` on Each Branch Immediately After Creating It?

```java
// This destroys parallelism if futures are created one at a time:
// for (Input item : inputs) {
//     Long value = CompletableFuture
//         .supplyAsync(() -> compute(item), executor)
//         .join(); // Waits before spawning the next task.
// }
```

Instead, launch independent futures within resource limits, then aggregate behind a barrier. If the second element depends on the first's output, express sequential dependency via `thenCompose` or an equivalent; never parallelize when data dependencies are unsatisfied.

## 8. Reactive Streams: Accumulating per `onNext` and Emitting Conditionally

In a Reactive Streams subscription, `onNext(item)` can update state repeatedly. `onComplete()` signals normal source completion; `onError(cause)` signals failure termination. To publish **one single result when a finite source completes**, accumulate inside the subscriber and emit the result in `onComplete`.

Java provides `java.util.concurrent.Flow.Subscriber`:

```java
import java.util.concurrent.Flow;

public final class SumSubscriber implements Flow.Subscriber<Long> {
    private Flow.Subscription subscription;
    private long sum = 0L;
    private long count = 0L;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        subscription.request(1); // Request first element.
    }

    @Override
    public void onNext(Long amount) {
        sum += amount;
        count++;
        subscription.request(1); // Grant more demand after processing.
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Aggregation failed: " + error);
    }

    @Override
    public void onComplete() {
        System.out.println("Sum = " + sum + ", count = " + count);
    }
}
```

This is an illustrative subscriber; real applications must define `long` overflow policies, subscription lifecycles, cancellation, and forwarding results downstream. This subscriber **does not emit intermediate results**. A continuously running stream may never invoke `onComplete`, so periodic reporting cannot rely on it.

For continuous streaming, three approaches are common:

1. **`scan` / running accumulation:** emit state after every element or update per operator contract.
2. **Windowed aggregate:** emit aggregates per window when triggers/watermarks meet conditions.
3. **Stateful keyed aggregate:** maintain per-key state and emit updates on business conditions, such as account balance or click totals.

API names and emission shapes vary across libraries. For instance, some `reduce` operators return only a single final result after source completion, whereas `scan` emits intermediate states. Therefore, for unbounded sources, **choosing when to emit results** is as important as the formula itself.

### Backpressure in Aggregations

`request(n)` is subscriber-granted demand controlling how many elements upstream may send under the Reactive Streams contract. A many-to-one aggregation still must pay attention to:

- Upstream ingestion and state update speed;
- Number of active keyed/windowed states retained;
- Buffer capacity for fast-arriving or out-of-order elements;
- Downstream's capacity to accept aggregated outputs, especially when many windows close simultaneously.

**Backpressure does not replace state size limits.** For example, even at a bounded input rate, a stream of continuously new keys can still grow `Map<key, state>` indefinitely without TTLs, eviction, window closing, or suitable storage policies.

## 9. Accumulation in Distributed Systems: The Right Formula Alone Is Not Enough

In distributed environments, an algebraically sound merge can still yield wrong answers because data is **duplicated, lost, or delayed**.

### Duplicate Data and Retries

Addition is associative and commutative, yet **not idempotent**:

```text
sum(100, 200) = 300
sum(100, 200, 200) = 500  // 200 was processed twice.
```

In pipelines with *at-least-once* delivery, a record may be redelivered after a retry or recovery. If business logic demands exact sums, design idempotency/deduplication based on transaction IDs or apply platform-supported checkpoint/commit guarantees. Associativity of addition **does not eliminate duplicates automatically**.

### Checkpoints and State

A keyed/windowed aggregation can hold substantial active state. When a worker fails, the runtime must restore state aligned with input source positions to avoid drops or double-counting. Checkpointing state out of sync with input offsets/events leads to inconsistent results upon recovery.

When a sink writes results to external systems, **internal framework exactly-once does not automatically guarantee exactly-once for all external side effects**. Verify commit/transaction support or sink idempotency.

### Ordering and Time

- **Sum, count, min/max:** usually independent of value order, yet still affected by duplicates, overflow, and missing-data handling.
- **String concatenation, list building, "latest value":** must define order, timestamp, or version; arrival order is not necessarily event order.
- **Event-time windows:** must define watermarks, allowed lateness, and whether to revise emitted results or drop late events.
- **Conditional aggregation:** if invalid or error events are filtered out, document how they affect counts and denominators in statistics.

When reproducible outputs are required, explicitly record calculation order, rounding policy, and versioning rather than relying on incidental worker schedules.

## 10. Choosing Operators and Avoiding Common Pitfalls

| Requirement | Typical Appropriate Choice | Key Considerations |
| --- | --- | --- |
| Traverse list in order building different-typed state | `foldLeft` | Seed, ordering, side effects, data depth |
| Sum/min/max over finite set | `reduce` | Identity, empty set, associativity if parallel |
| Compute sum and average together | `aggregate` with `(sum,count)` | Never average local averages |
| Compute revenue per customer | `keyBy` / `groupBy` + aggregate | Keyed partitioning, state management, skew |
| Per-minute metrics on unbounded stream | Windowed aggregate | Triggers, watermarks, lateness, and TTL |
| Update running total after every event | `scan` / running aggregate | Emission rate, demand, state writes |
| Combine results from independent futures | `allOf` + reduce/aggregate | Branch failures, future count caps |
| Collect elements into `List` or `Map` | `collect` / appropriate collector | Never use shared mutable identity with `reduce` |

Mistakes to avoid:

1. **Using a non-associative merge in parallel execution:** results can change when worker counts change.
2. **Picking the wrong identity:** e.g., taking `max` with identity 0 on negative numbers yields wrong results.
3. **Merging local averages with a simple average:** ignores differing group sizes.
4. **Waiting for an unbounded stream to end before reporting:** node holds state without ever publishing results.
5. **Retaining unbounded keyed state:** drives up memory usage and checkpoint pressure.
6. **Confusing completion, timeout, and error:** emits incomplete final results or hides failures.
7. **Ignoring duplicates on retry:** sum inflates even though addition is associative.
8. **Ignoring `null` and missing-field contracts:** silently treating invalid values as zero corrupts statistics.

## 11. Self-Check Exercises

**Question 1.** Compute `foldLeft(10, [2,3], (acc,x) -> acc - x)`. If you split the sequence into two partitions and use subtraction to merge results, is the result guaranteed to stay the same?

*Answer:* Sequential fold yields `(10 - 2) - 3 = 5`. Subtraction is not associative, so grouping or merge order cannot be arbitrarily changed.

**Question 2.** Does `reduce` without a seed on an empty list return 0?

*Answer:* Not necessarily. For instance, `Java Stream.reduce(BinaryOperator)` returns `Optional.empty()`. With `reduce(0, sum)`, an empty list returns 0 because the identity is specified.

**Question 3.** Worker A processes `[10,20,30]`; worker B processes `[100]`. What is the overall average? Why can't you average the two local averages?

*Answer:* Sum is `160`, count is `4`, average is `40`. The unweighted average of `20` and `100` is `60`, which is wrong because the groups have different sizes. Merge `(sum, count)` instead.

**Question 4.** A Publisher continuously emits transactions and never sends `onComplete`. Should you use a `reduce` that emits only on completion to compute per-minute revenue?

*Answer:* No. Use a windowed aggregate or periodic trigger with policies for event time, lateness, and state.

**Question 5.** A transaction of 200 is processed, then redelivered after an incident. Does using only the addition operator guarantee the correct sum?

*Answer:* No. Deduplication or appropriate processing and commit guarantees are required. Addition is associative, not idempotent.

**Question 6.** Two workers share one mutable `ArrayList` as the identity in a parallel `reduce`. What is the risk?

*Answer:* Race conditions, duplicate elements, wrong ordering, or violation of the reduction contract. Use a collector that allocates independent per-partition state or immutable state with a proper combiner.

## Key Takeaways

**`fold`** emphasizes starting from an initial state and updating sequentially across elements. **`reduce`** emphasizes combining elements or intermediate results, typically requiring associativity and a valid identity for safe parallelization. **`aggregate`** expresses summarizing with dedicated state—supporting initialization, accumulation, partition merging, and finishing—often per key or window.

In practical dataflow systems, making an accumulation both **correct** and **operationally stable** requires specifying aggregation scope, empty-input handling, algebraic properties of merging, emission timing, backpressure behavior, state bounds, and recovery mechanisms under failures or duplicate events. A sum formula that works on one machine becomes a reliable distributed aggregation only when those contracts are clearly stated and enforced.

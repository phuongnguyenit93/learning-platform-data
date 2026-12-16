# Output Ordering and Determinism Requirements

When composing multiple data streams, the critical question is not only **which elements are emitted**, but also **in what order they appear**. A pipeline can produce the exact right set of elements yet emit them in different orders across runs. For financial transactions, state updates, time-ordered event processing, or report generation, that difference can directly impact correctness.

In dataflow, output ordering and *determinism* are governed by input ordering, composition operator type, parallelism, task completion schedules, partition keys, timestamps, and late-event policies. This lesson belongs to the **Stream Composition** chapter of the **DATAFLOW_PROGRAMMING** module, focusing on specifying ordering contracts, choosing appropriate operators, and controlling outcomes when implementing with Java or Reactive Streams.

## 1. Output Ordering Is Part of the Stream Contract

A stream is not merely an unordered set of values. For ordered streams, the **relative position** of each element matters:

```text
Input:  A, B, C
Output: A, B, C  -> order preserved
Output: B, A, C  -> same set of values, different order
```

The two outputs are equivalent if business logic cares only about the value set; they are **not equivalent** if downstream interprets the first item as the earliest event, the latest version, or the transaction that must execute first.

Distinguish these terms:

| Concept | Meaning |
| --- | --- |
| **Encounter order** | The order defined by the source or collection for its elements |
| **Emission order** | The order elements leave an operator's output |
| **Completion order** | The order in which asynchronous tasks finish |
| **Event time** | When the event actually occurred per business timestamp |
| **Processing time** | When the system receives or processes the event |
| **Deterministic result** | Identical inputs and contractual execution conditions produce equivalent outputs across required dimensions such as values, order, and state |

These orders do not match automatically. For example, three requests are sent in order A, B, C, while response latencies arrive in order B, C, A. Emitting immediately upon each future finishing yields completion order. Preserving input order requires buffering or sorting results to emit A, B, C.

### Determinism Has Multiple Levels

- **Deterministic value:** final computed values match even if intermediate item order differs.
- **Deterministic sequence:** both values and emission order match identically.
- **Deterministic state transition:** the same event sequence and initial state yield the same final state.
- **Reproducible execution:** required behavior can be reproduced for testing/debugging; typically requires controlling time, randomness, external calls, and side effects.

Not every pipeline needs global ordering. The contract should clarify whether ordering is guaranteed **within each source**, **within each key**, **within each window**, or **across the entire output**.

## 2. Why Can Stream Composition Change Ordering?

Suppose two sources A and B emit concurrently. If the runtime forwards elements as soon as they arrive, output can interleave based on execution schedules:

```mermaid
sequenceDiagram
    participant A as Stream A
    participant B as Stream B
    participant M as Merge
    A->>M: A1
    B->>M: B1
    B->>M: B2
    A->>M: A2
    Note over M: Output: A1, B1, B2, A2
```

Another run could yield `A1, A2, B1, B2` if emission rates or thread scheduling shift. Without a priority rule between A and B, either interleaving is valid.

Common causes:

1. **Independent sources:** each source has its own rate and emission timing.
2. **Asynchronous processing:** a task for a later item may finish before an earlier item's task.
3. **Parallelism:** multiple workers process partitions or elements concurrently.
4. **Buffering and backpressure:** items sit in queues and forward when downstream has demand.
5. **Distributed networks:** latency, retries, and routing alter arrival times.
6. **Operator composition:** `merge`, `concat`, `zip`, `flatMap`, and similar operators have different ordering contracts.

Non-deterministic ordering does not mean corrupt data. It simply means the pipeline **makes no promise of a specific global order**. If downstream needs ordering, express that requirement using suitable operators or protocols.

## 3. Composition Operators and Their Ordering Contracts

### `concat`: Complete the Prior Stream Before Moving to the Next

`concat(A, B)` emits A's elements in A's order; only after A completes normally does it emit B's elements in B's order:

```text
A: A1 -> A2 -> COMPLETE
B:                 B1 -> B2 -> COMPLETE
concat: A1 -> A2 -> B1 -> B2 -> COMPLETE
```

Importantly, **B may already have ready data that remains unemitted** while `concat` consumes A. If A never ends, B may never be processed. `concat` fits when cross-source ordering is a business requirement, though it can raise latency or starve subsequent sources.

### `merge`: Interleave by Emission Time

`merge(A, B)` forwards items from sources as they arrive and are processed. Interleaving across sources is generally not guaranteed:

```text
A: A1 ------ A2 --------
B: --- B1 ------ B2 ----
merge may emit: A1, B1, A2, B2
or:             A1, B1, B2, A2
```

Within each source, emission order is typically preserved per the publisher/operator contract; however, there is no global order across two independent sources without keys or timestamps plus sorting rules.

### `zip`: Pair by Position

`zip(A, B)` pairs the 1st element of A with the 1st element of B, the 2nd with the 2nd, etc.:

```text
A: A1 -> A2 -> A3
B: B1 -> B2 -> B3
zip: (A1,B1) -> (A2,B2) -> (A3,B3)
```

`zip` preserves positional alignment of paired elements. It does not match by business key. If two streams arrive skewed in time while preserving positional correspondence, `zip` waits for the slower branch. If elements are dropped or reordered, positional pairing produces business-incorrect pairs.

### `combineLatest`: Combine Latest Values

Once every source has emitted at least one value, `combineLatest` can emit a new result whenever any source updates, using the latest values of the remaining sources:

```text
A: A1 -------- A2 --------
B: ---- B1 -------- B2 ---

Once A1 and B1 arrive: (A1, B1)
When A emits A2:       (A2, B1)
When B emits B2:       (A2, B2)
```

This suits UI state or computations combining current values. It **does not guarantee values in a tuple originated at the same timestamp**, and does not replace keyed joins or timestamp synchronization.

### Comparison Table

| Operator | How it combines | Guaranteed ordering | When appropriate |
| --- | --- | --- | --- |
| `concat` | Chains streams sequentially | Per stream; later streams emit after earlier ones | Sequential steps or source priority |
| `merge` | Interleaves items as they arrive | Usually preserves per-source order; no global order guarantee | Merging independent events, favoring low latency |
| `zip` | Pairs by position | By index pair | Two positionally corresponding streams |
| `combineLatest` | Uses latest value per source | Update order depends on emission timing | Combined state from multiple sources |
| `sort` / `sorted` | Buffers then sorts by key | By comparator; requires tie-breakers | Outputs requiring global ordering |
| `groupBy` / `keyBy` | Splits by key | May preserve order within each group per contract; cross-group order unfixed | Independent per-customer/account processing |

Operator names and exact ordering details vary across libraries. Always read documentation for the specific operator, especially with delay-error variants, prefetching, or concurrency limits.

## 4. Asynchrony: Completion Order Differs from Input Order

Suppose three input elements A, B, and C are processed by three service calls with these response times:

| Element | Submission order | Processing duration | Completion order |
| --- | ---: | ---: | ---: |
| A | 1 | 300 ms | 3 |
| B | 2 | 80 ms | 1 |
| C | 3 | 150 ms | 2 |

Emitting results as each future finishes produces B, C, A. This is **completion order**. To preserve input order, retain original positions and emit only in index order:

```mermaid
flowchart LR
    A["Input A (index 0)"] --> X["Async processing"]
    B["Input B (index 1)"] --> X
    C["Input C (index 2)"] --> X
    X --> R["Completion order: B, C, A"]
    R --> O["Buffer by index"]
    O --> S["Output: A, B, C"]
```

Ordered buffering incurs cost: if the first item is very slow while later items finish fast, later results must wait and buffers expand. This is **head-of-line blocking**. Capping concurrency and buffer sizes is part of system design, not merely performance tuning.

### Java Streams: `forEach` vs. `forEachOrdered`

A Java `Stream` has an encounter order if its source is ordered, such as a `List`. On a parallel stream:

- `forEach` does not guarantee encounter order; actions may execute across multiple threads.
- `forEachOrdered` executes actions in the stream's encounter order, even if earlier pipeline stages ran in parallel.
- `unordered()` explicitly drops encounter-order constraints to give the runtime more optimization freedom.

Example:

```java
import java.util.List;

public class StreamOrdering {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3, 4, 5);

        System.out.println("forEachOrdered:");
        values.parallelStream()
            .map(x -> x * 10)
            .forEachOrdered(System.out::println);

        System.out.println("forEach:");
        values.parallelStream()
            .map(x -> x * 10)
            .forEach(System.out::println);
    }
}
```

`forEachOrdered` prints 10, 20, 30, 40, 50 in order. `forEach` may print in another order depending on execution scheduling; never write tests asserting a fixed order for it. Preserving action order in `forEachOrdered` can also limit parallelism at the output stage.

**Note:** collection encounter order does not mean every source is ordered. `HashSet` provides no stable encounter order like `List`; if the source lacks order, `forEachOrdered` cannot conjure business order that the source never provided.

### Preserving Input Order with `CompletableFuture`

A straightforward approach is keeping futures in a list matching input order. Even when futures complete in arbitrary order, reading results via the list returns input order:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;

public class FutureOrdering {
    static CompletableFuture<String> fetch(String id, Executor executor) {
        return CompletableFuture.supplyAsync(() -> {
            // Replace with actual async I/O call.
            return "result-" + id;
        }, executor);
    }

    public static void main(String[] args) {
        var executor = Executors.newFixedThreadPool(3);
        try {
            List<String> ids = List.of("A", "B", "C");
            List<CompletableFuture<String>> futures = ids.stream()
                .map(id -> fetch(id, executor))
                .toList();

            CompletableFuture<Void> all = CompletableFuture.allOf(
                futures.toArray(new CompletableFuture<?>[0])
            );

            List<String> orderedResults = all.thenApply(ignored ->
                futures.stream()
                    .map(CompletableFuture::join)
                    .toList()
            ).join();

            System.out.println(orderedResults);
        } finally {
            executor.shutdown();
        }
    }
}
```

Output is `[result-A, result-B, result-C]` because order is determined by the futures' positions in the list. `allOf` is just a barrier and does not sort results. This waits for **all** futures before creating the list; to emit incrementally in input order, use a reorder buffer or an order-preserving stream operator.

## 5. Preserving Order vs. Optimizing Throughput

Strict ordering carries costs:

- Buffering early-completing items to wait for preceding items;
- Limiting concurrency or prefetch volume;
- Increasing output latency when one item stalls;
- Growing memory and checkpointed state;
- Restricting scheduler freedom to pick the next ready item.

Conversely, allowing emission in completion order can improve latency and throughput when items are independent. The decision depends on business needs:

| Scenario | Typical ordering requirement |
| --- | --- |
| Updating balances on the same account | Needs ordering by version or sequence number |
| Processing independent images in a batch | Completion order acceptable; retain index if displaying in position |
| Logging events from multiple services | Usually needs timestamps/trace context; do not assume a global order |
| Counting total transactions | Order-independent if aggregation is associative/commutative |
| Sending sequential notifications to a user | Needs ordering per user key |
| Combining latest price and exchange rate for display | Latest-value semantics usable rather than strict simultaneous sync |

### Head-of-Line Blocking

```text
Input:      A       B       C       D
Duration:   slow    fast    fast    fast
Completion:         B       C       D       A

Order preserved:
Output:     (wait)  (wait)  (wait)  A -> B -> C -> D

Emit as finished:
Output:             B -> C -> D -> A
```

If ordering is required within each key rather than globally, **partition by key**: events sharing a key run sequentially while distinct keys execute in parallel. That is usually a much better trade-off than imposing a single global queue.

## 6. Ordering by Key, Timestamp, and Partition

In distributed systems, "order" must be scoped to a concrete domain:

1. **Per-partition order:** items within the same partition follow offset/sequence per the source contract.
2. **Per-key order:** all events with the same `accountId` or `customerId` traverse the same logical partition or sequential stream.
3. **Event-time order:** sorted by event timestamp; requires handling late arrivals.
4. **Global order:** every item across every partition has a single total order. This requires cross-node coordination and typically incurs substantial cost.

Timestamps alone do not establish a total order. Two events can share the exact same timestamp; machine clocks can drift; late arrivals can carry earlier event times. When deterministic order is required, add a contractual tie-breaker such as `partitionId + offset`, sequence number, or event ID.

### Event Time vs. Processing Time

```text
Event A: eventTime = 10:00:02, arrived at 10:00:05
Event B: eventTime = 10:00:01, arrived at 10:00:03

Processing order: B -> A
Event-time order: B -> A

Event C: eventTime = 10:00:00, arrived at 10:00:07
Processing order: B -> A -> C
Event-time order: C -> B -> A
```

When aggregating by event time, systems can wait for watermarks to determine when windows have sufficient data within lateness thresholds. A watermark is a progress estimate, not an absolute proof that older events cannot appear. Late-event policies may drop them, send to side outputs, or update previously emitted results.

### Ordering and Aggregate Determinism

If an aggregation uses an **associative and commutative** combine operation such as non-overflowing integer addition, interleaving may not alter the final value. However, if the computation keeps the last item, concatenates strings, updates by version, computes deltas between consecutive events, or applies ordered side effects, ordering determines the outcome.

Even floating-point addition can vary slightly due to rounding when grouping changes. **Never generalize the commutativity of a single addition to claim the whole pipeline is order-independent.** Validation, deduplication, version selection, or other side effects may still depend on sequence.

## 7. Achieving Deterministic and Reproducible Results

Producing identical outputs from identical inputs requires controlling more than calling an operator named "ordered":

| Factor | Nondeterminism risk | Control |
| --- | --- | --- |
| Source lacks encounter order | Input sequence varies across reads | Sort by stable key or enforce deterministic source order |
| Parallel processing | Completion order varies | Use ordered operators or reorder by sequence |
| Multiple independent sources | Interleaving shifts | Define merge policy, keys, or timestamps |
| Comparator without tie-breaker | Tied elements can swap positions | Add a unique tie-breaker |
| Wall-clock current time | Output depends on execution time | Pass clock/timestamp as explicit input |
| Randomness | Output changes between runs | Use fixed seed when reproducibility is needed |
| Mutable external services | Same event sees different lookup data | Store snapshots/versions or lookup results |
| Side effects inside operators | Execution order follows scheduler | Isolate side effects; use ordered sinks/partitions |
| Retries and duplicates | Elements applied multiple times | Idempotency keys and deduplication |
| Late events | Window output changes post-emission | Specify watermarks, lateness, and update policies |

### Comparators Must Define a Clear Total Order

Suppose orders are sorted by `createdAt`. If two orders share the same timestamp, a timestamp-only comparator cannot decide which comes first. If downstream requires stable ordering, add a secondary key:

```java
import java.time.Instant;
import java.util.Comparator;

record OrderEvent(String orderId, Instant createdAt) {}

Comparator<OrderEvent> stableOrder =
    Comparator.comparing(OrderEvent::createdAt)
        .thenComparing(OrderEvent::orderId);
```

When `orderId` is unique and stable, the comparator resolves ties deterministically. Note that sorting orders **only the records already received**; if late events arrive later, already-emitted results are not automatically re-sorted. Buffer until a watermark/completion point or emit explicit update events.

### Side Effects Must Not Rely on Arbitrary Execution Order

Never send emails, debit balances, or write external state directly inside parallel `map`/`forEach` callbacks while assuming side effects occur in input order. Instead, separate:

1. Pure transformations computing values;
2. Attaching sequences/keys and resolving order;
3. Delivering to sinks with required ordering guarantees;
4. Using idempotency/transactions to handle retries.

If per-account ordering is needed, serialize at the account partition rather than locking the entire pipeline.

## 8. Testing Ordering Contracts

Tests must not accidentally depend on ordering that an operator does not guarantee. There are two test categories:

**When order is required:**

- Assert exact sequence, not merely element sets;
- Deliberately inject out-of-order completions to verify reordering;
- Test a slow first element followed by fast subsequent elements;
- Test duplicate sequences, missing sequences, and late events;
- Test cancellation/errors while the reorder buffer holds items.

**When order is not required:**

- Compare as sets or sort/normalize outputs inside the test;
- Verify each element appears the exact expected number of times;
- Verify order-independent aggregate results where algebraic laws hold;
- Never assert a single arbitrary interleaving of `merge` or `forEach`.

An illustrative test for parallel streams:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class StreamOrderingTest {
    @Test
    void forEachOrderedKeepsEncounterOrder() {
        List<Integer> output = new java.util.ArrayList<>();
        List.of(1, 2, 3, 4).parallelStream()
            .map(x -> x * 10)
            .forEachOrdered(output::add);

        assertEquals(List.of(10, 20, 30, 40), output);
    }
}
```

This test illustrates checking `forEachOrdered`'s contract; in production code, avoid mutating shared unsynchronized collections from concurrent callbacks. `forEachOrdered` runs the action strictly in encounter order, so a local list works in this example. For unordered operators, test properties invariant under interleaving.

## 9. Selecting Policies Based on Business Requirements

Before composing two or more streams, answer these questions:

1. **Is order required?** If so, per source, per key, by timestamp, by index, or globally?
2. **When multiple sources emit together, what takes precedence?** Allow interleaving, chain sequentially, or pair by key?
3. **Can out-of-order async completions emit immediately?** Or must input order be preserved?
4. **What if the head element is slow or never finishes?** Are there timeouts, buffer bounds, skipping, or dead-letter handling?
5. **How are late events handled?** Drop, update, emit a new version, or wait for watermarks?
6. **What level of determinism is needed?** Same value set, same sequence, or fully reproducible state transitions?
7. **Are there side effects?** If so, where are ordering and idempotency enforced?

A practical rule is to **enforce ordering at the narrowest scope required by business logic**. If ordering is needed only per `accountId`, enforce per-account ordering while allowing different accounts to run concurrently. If an aggregation is commutative and order-independent, drop ordering constraints to boost throughput.

## 10. Self-Check Exercises

**Question 1.** Two streams A and B are each internally ordered. Does `merge(A, B)` guarantee all of A appears before all of B?

*Answer:* No. `merge` typically interleaves items based on emission timing and processing availability. If all of A must precede B, use `concat` or an equivalent rule.

**Question 2.** Three futures are created in order A, B, C but complete in order B, C, A. Stored in a `List` in creation order, awaited via `allOf`, and joined along the list—what is the result order?

*Answer:* A, B, C. `allOf` waits for all to finish; the list preserves creation positions. Completion order does not alter list element order.

**Question 3.** Does `forEach` on a parallel stream with encounter order guarantee actions run in source order? Which API expresses that requirement?

*Answer:* `forEach` does not guarantee order. Use `forEachOrdered` when actions must follow encounter order.

**Question 4.** Two events share the same timestamp. Is sorting solely by timestamp sufficient for reproducible ordering?

*Answer:* No, unless the comparator includes a tie-breaker. Add a stable unique secondary key such as `eventId` or `partitionId + offset`.

**Question 5.** An integer sum is computed by merging multiple partitions. Can interleaving order be ignored?

*Answer:* Yes, provided addition and the numeric type satisfy associativity/commutativity without overflow, duplicates, or order-dependent steps. Do not extrapolate that to the entire pipeline.

**Question 6.** A pipeline preserves input order, but the first item stalls while later items finish. What is the risk?

*Answer:* Head-of-line blocking: later outputs must wait, buffers grow, and latency spikes. Apply timeouts, cap concurrency/buffers, or relax the ordering contract if business permits.

## Summary

Output ordering is **part of the dataflow contract**. `concat` enforces sequential stream order, `merge` permits interleaving, `zip` aligns by position, and `combineLatest` uses latest values. Asynchronous execution also separates input order from completion order; preserving order requires buffering and can cause head-of-line blocking.

To achieve deterministic results, specify ordering scope, keys and timestamps, late-event policies, tie-breakers, side effects, and retries. Preserve order only at the granularity business logic demands; algebraically suitable transformations can execute in parallel while producing accurate final values. When the contract is explicit and properly tested, pipelines optimize throughput without sacrificing correctness.

# Verifying Optimizations Preserve Semantics

## Lesson Objectives

Optimizing a dataflow graph can cut CPU, memory, serialization, network transfers, or queue waits. Yet a faster pipeline is not necessarily still correct. Pushing a filter ahead of a transform can skip errors or side effects; parallelizing aggregations can alter floating-point results; batching can shift ordering and failure boundaries; changing partitioning can corrupt per-key state; caching can serve stale data.

Therefore, every optimization must be verified against an explicit semantic contract. We must know what the pipeline guarantees regarding output records, ordering, time, state, errors, retries, and side effects—then compare the original implementation against the optimized implementation on identical inputs and conditions.

After this lesson, learners will be able to:

- Define the observable semantics of a pipeline before optimizing.
- Distinguish execution-only optimizations from optimizations that change results.
- Evaluate safety conditions for filter pushdown, projection, fusion, and common subexpression elimination.
- Verify aggregations, parallelism, partitioning, and ordering.
- Assess impacts of batching, buffering, windows, and checkpoints.
- Ensure caching/reuse never violates freshness or side effects.
- Design differential, property-based, metamorphic, and stateful tests.
- Test retries, duplicates, cancellation, and failure boundaries.
- Benchmark only after correctness gates pass.
- Use rollouts, canaries, and invariant metrics to catch regressions.

## 1. Defining Semantics to Preserve

A logical graph specifies transformations and dependencies. When optimizing a physical execution plan, the runtime may fuse operators, vary parallelism, form batches, alter partitioning, or recompute values. What matters is that results still satisfy the contract downstream consumers and users rely on.

~~~mermaid
flowchart LR
    S["Input events"] --> G["Logical graph"]
    G --> O["Original physical plan"]
    G --> P["Optimized physical plan"]
    O --> R1["Observable result"]
    P --> R2["Observable result"]
    R1 --> C["Semantic comparison"]
    R2 --> C
    C --> D["Correctness gate"]
~~~

### Observable Semantics

Before optimizing, document everything observable:

| Aspect | Questions to Answer |
|---|---|
| Output values | Which records are emitted and what are each field's values? |
| Multiplicity | Does each event appear once, possibly multiple times, or can it be dropped? |
| Ordering | Global order, per-key order, or unordered? |
| Time | Event time or processing time? When do windows/triggers emit? |
| State | What do state keys, transitions, and cleanup mean? |
| Errors | Are bad inputs rejected, retried, routed to DLQ, or fatal to the graph? |
| Side effects | How many times are databases/APIs/messages created or updated? |
| Delivery | At-most-once, at-least-once, or transactional/exactly-once effects? |
| Cancellation | Does cancelling an operation stop downstream and free resources? |
| Freshness | Is there a staleness bound or version requirement on results? |

Not every pipeline needs to preserve every execution detail. For example, if the contract guarantees only per-customer ordering, changing order between different customers may be valid. Conversely, if downstream relies on global ordering, reordering is a semantic change.

### Contract-Equivalent Results

Two implementations are equivalent when every valid input and every scenario within the contract produces the same permitted observable outcomes.

Practical comparison approaches:

- Compare sequences if the contract mandates order.
- Compare multisets if only values and multiplicity matter.
- Compare state snapshots if operator state is observable.
- Compare side-effect ledgers if external effects occur.
- Compare error categories and routing if errors are part of the contract.
- Compare event-time outputs, watermarks, and late-data behavior for time-based streams.

Never apply a single comparison rule blindly to every graph.

## 2. Classifying Optimizations

| Optimization | Goal | Primary Semantic Risks |
|---|---|---|
| Filter pushdown | Drop records early | Non-equivalent predicate, skipped errors/side effects |
| Projection pushdown | Read only needed fields | Dropping fields needed for filters, keys, audits, or downstream |
| Operator fusion | Cut scheduling/queue overhead | Altered exception boundaries, resource lifecycles, or concurrency |
| Common subexpression elimination | Reuse identical computations | Impure computations with side effects, clock dependencies, or mutable state |
| Partial aggregation | Trim shuffled data | Non-associative/non-commutative aggregates |
| Parallel execution | Increase throughput | Altered ordering, races, and state ownership |
| Repartitioning | Balance load or locality | Altered per-key ordering/partition mapping |
| Batching | Cut I/O overhead | Altered latency, atomicity, partial failures, and retry scope |
| Caching/materialization | Avoid recomputation | Stale results, incomplete cache keys, broken invalidation |
| Checkpoint/recovery optimization | Cut snapshot time | Missing in-flight data or shifted replay boundaries |

Each optimization needs its own assumptions, invariants, tests, and metrics. Do not lump them all into one end-to-end benchmark looking solely at throughput.

## 3. Safety Conditions: Pure, Deterministic, and Total

A transformation is straightforward to prove equivalent when it is:

- **Pure:** mutates no external state and causes no side effects.
- **Deterministic:** identical inputs and context yield identical outputs.
- **Total over valid inputs:** introduces no new failures and skips no errors required by contract.
- **Free of out-of-contract order dependencies:** does not read clocks, randomness, mutable global state, or unguaranteed iteration orders.

### Pure Transformation

~~~java
static int normalizeAmount(int amount) {
    return Math.max(amount, 0);
}
~~~

This function depends solely on its input and mutates no external state. The runtime can recompute or reuse its output without altering side effects.

### Impure Transformation

~~~java
static Order enrich(Order order) {
    auditLog.write(order.id());
    return order.withCheckedAt(Instant.now());
}
~~~

This function writes to an audit log and reads the clock. Calling it once, twice, or skipping it yields different outcomes. It cannot be freely cached, fused, reordered, or eliminated without defining audit/time semantics.

### Determinism Depends on Context

A computation can be deterministic once context—such as schema version, exchange-rate snapshot, config version, event timestamp, reference data snapshot, and random seed—is fixed.

If context shifts between runs, differing outputs are not necessarily regressions. Pin or record context in test fixtures.

## 4. Verifying Filter Pushdown

Filter pushdown moves predicates closer to the source to avoid parsing, deserializing, or transforming unneeded records.

### Conditions Preserving Output

Original graph:

~~~text
input -> normalize -> filter(eligible) -> sink
~~~

Optimized graph:

~~~text
input -> filter(mayBeEligible) -> normalize -> filter(eligible) -> sink
~~~

For safety:

1. mayBeEligible must be a superset: never drop any record the original graph would emit.
2. Predicates and normalize must be pure/deterministic.
3. Normalize must produce no side effects required for dropped records.
4. Error behavior must remain contract-equivalent.
5. If normalize can throw, decide whether skipping records prior to normalize is permitted.

### Non-Equivalent Example

~~~java
List<Integer> values = List.of(-5, 0, 5);

List<Integer> original = values.stream()
    .map(Math::abs)
    .filter(value -> value > 0)
    .toList();

List<Integer> changed = values.stream()
    .filter(value -> value > 0)
    .map(Math::abs)
    .toList();
~~~

For input -5, the original emits 5 while the modified version drops it. Moving the filter past map changed semantics.

### Conditional Predicate Pushdown

A source has an `orders` topic holding all order events alongside invalid or non-order records. Topic filtering can serve as a conservative prefilter while keeping the original business filter after normalize. The contract must guarantee no valid order arrives on another topic.

### Test Invariants

- Every output of the original graph passes the prefilter.
- Output sequences/multisets match across both graphs per contract.
- Invalid inputs and exceptions follow identical policies.
- Dropped records produce no contract-required side effects.
- The number of records reaching normalize drops as expected.

## 5. Projection Pushdown and Schema Pruning

Projection pushdown reads or forwards only needed fields, trimming payloads and serialization.

Before dropping a field, check whether it is used for filtering or validation, partition/grouping keys, deduplication/idempotency keys, event-time/watermark/window assignment, audit/lineage/schema evolution, error handling/DLQ metadata, or downstream consumers/replays.

### Fields That Look Unused Yet Matter

A pipeline may not use customerId to sum totals, yet still need it to partition by customer or preserve per-customer ordering. Stripping the field before partitioning can corrupt state or create hot partitions.

### Schema Evolution

Projections must remain compatible across old and new schema versions. Test missing optional fields, default values, unknown fields, nulls and empties, type/meaning shifts across versions, and older consumers reading newer events.

Do not compare only parsed payloads under one single schema version.

## 6. Operator Fusion and Common Subexpression Elimination

### Operator Fusion

Fusion combines multiple operators into one execution task to cut queue handoff, scheduling, and serialization overhead.

~~~mermaid
flowchart LR
    subgraph Before["Before fusion"]
      A1["Map"] --> Q1[("Queue")] --> B1["Filter"] --> Q2[("Queue")] --> C1["Enrich"]
    end
    subgraph After["After fusion"]
      A2["Map + Filter + Enrich"]
    end
~~~

When operators are pure and data passes unchanged, fusion usually preserves outputs. Still verify exception boundaries, which operators previously retried independently, whether per-stage metrics/logs disappear or merge, whether resources still close on proper lifecycles, whether blocking calls tie up workers of other stages, and whether backpressure still applies at required boundaries.

Fusion can improve throughput while reducing isolation. Never fuse a blocking call onto an event loop merely to shave queue overhead.

### Common Subexpression Elimination

If two branches both compute normalize(customer), the runtime can share the result:

~~~mermaid
flowchart TD
    I["Customer input"] --> N["Normalize once"]
    N --> A["Risk branch"]
    N --> B["Offer branch"]
~~~

Safe only when pure, with identical inputs and identical context/versions. If normalize queries a changing database, reads a clock, or returns a mutable object, two separate calls could differ.

### Mutable Results

If two branches share one mutable object, one branch can mutate data the other branch reads. Use immutable values, defensive copies, or clear ownership; test mutation and concurrency.

## 7. Verifying Partial Aggregation

Partial aggregation computes local results before shuffling, then merges partials across partitions.

~~~mermaid
flowchart TD
    S["Input records"] --> P1["Partition 1: local aggregate"]
    S --> P2["Partition 2: local aggregate"]
    S --> P3["Partition 3: local aggregate"]
    P1 --> M["Merge partial results"]
    P2 --> M
    P3 --> M
    M --> R["Final result"]
~~~

### Mathematical Requirements

Merging generally requires associativity:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

If merge order can vary, commutativity is needed:

\[
a \oplus b = b \oplus a
\]

An identity element is also needed when runtimes create empty partitions or initial accumulators:

\[
a \oplus e = e \oplus a = a
\]

### Suitable Examples

- Non-overflowing integer sums or arbitrary-precision integers.
- Min/max with properly defined domains and identities.
- Counts when non-overflowing.
- Combining sum and count to compute averages.

### Error-Prone Examples

- Averaging partition averages when partitions have unequal record counts.
- String concatenation when order matters.
- Appending to lists if output must preserve input order.
- Aggregates that round at every step.
- Functions updating external counters or emitting messages.

Correct partitioned averaging merges sums and counts:

\[
average = \frac{\sum partitionSum}{\sum partitionCount}
\]

Never take an unweighted mean of partition averages unless every partition holds identical item counts.

### Floating-Point Numbers

Floating-point arithmetic is not associative due to rounding:

\[
(10^{16} + (-10^{16})) + 1 \neq
10^{16} + ((-10^{16}) + 1)
\]

Parallel aggregations can differ by a few ULPs or more depending on inputs. Contracts must choose bitwise determinism, an allowable absolute/relative tolerance, more stable summation such as pairwise/Kahan, or fixed merge orders when reproducibility is required.

### Overflow and Rounding

long can overflow; changing grouping can trigger intermediate overflows differently. BigInteger provides exact integer summation at higher CPU/memory cost. BigDecimal rounding per operation can also become order-dependent. Tests must cover realistic ranges and boundary values.

## 8. Parallelism and Ordering

Parallelism lets multiple partitions run concurrently. Results may complete in an order different from input order.

### When Output Order Is Not Guaranteed

If the contract requires only multiset equality, compare outputs as multisets. Do not sort outputs in production just to pass tests; sorting adds latency and memory.

### When Ordering Must Be Preserved

- Assign sequence numbers at the source.
- Partition by key when only per-key ordering is needed.
- Use ordered merges or reorder buffers.
- Define timeout/gap policies for missing sequences.
- Measure head-of-line blocking and reorder buffer memory.

### Parallel Side Effects

Two parallel branches may update the same resource. When update order matters, enforce per-key serialization, transactions, or compare-and-set. Raising parallelism alone does not guarantee valid state transitions.

### Testing Concurrency

- Run identical inputs across multiple parallelism levels.
- Repeat tests across varying schedules.
- Inject deterministic-seed randomized delays.
- Inspect outputs, state, and side-effect ledgers.
- Test races on hot keys and cancellations.

## 9. Partitioning and Key Semantics

Repartitioning changes task mapping while having to preserve grouping contracts.

Before changing a partitioner, verify key extraction, null-key handling, hash stability across processes/versions, key serialization/canonicalization, per-key ordering, per-partition state restores, and hot-key splitting.

### Hash Partitioning

If a hash function changes, identical keys route to different partitions. For stateful streams, state must be migrated/repartitioned rather than merely swapping routing configs.

### Salting Hot Keys

Salting splits one hot key across subkeys for partial aggregation, then merges back to the original key. Tests must prove every record receives exactly one salt, no records are lost or duplicated, salt removal restores the exact grouping key, window/timestamp and late-data semantics hold, and side effects occur only after final aggregation if required by contract.

### State Ownership

State keyed by customer/device/order must stay with its logical owner or transfer cleanly during rescaling. Test snapshot/restore before and after parallelism changes.

## 10. Batching and Buffering Can Alter Semantics

Batching cuts I/O or serialization overhead, yet changes operation boundaries.

| Concern | Verification Question |
|---|---|
| Ordering | Is order preserved within and across batches? |
| Latency | Does batch accumulation fit within SLAs? |
| Atomicity | Does a batch commit all-or-nothing or support partial success? |
| Retries | Does retrying a whole batch repeat already-succeeded records? |
| Failures | Does one bad record fail the whole batch or get isolated? |
| Backpressure | Are buffers bounded by both records and bytes? |
| Cancellation | Does cancelling a batch lose uncommitted records? |

### Partial Batch Failures

If a sink writes 100 records, commits 97, and fails, retrying the whole batch can duplicate the 97 succeeded records. Per-record idempotency, explicit response mapping, or atomic batch transactions are required.

### Buffering

Large buffers boost throughput while extending queue residence and memory. If overflow drops records, that is a correctness change unless loss is permitted by contract.

### Batch Equivalence Testing

Run identical inputs at batch sizes 1, 10, and 100 and compare output values/multiplicity, contract ordering, durable side-effect counts, error/DLQ routing, source ACK/offsets, latency, and memory budgets.

## 11. State, Window, and Event-Time Semantics

Stateful stream optimizations must preserve time and state lifecycles.

### Windows

Altering window size, slide, allowed lateness, or triggers is not a pure optimization if window outputs change.

Verify event-time timestamps, watermark progression, late-event policies, early/on-time/late triggers, session-window merging, state cleanup and TTLs, and retraction/update emissions if supported by the runtime.

### Reordering Before Windows

Introducing reordering or parallel stages before a window can alter processing-time behavior. Event-time windows tolerate out-of-order arrivals within watermark/allowed-lateness bounds, yet boundary events arriving right before/after watermarks must be tested.

### State TTL

Too short a TTL can expire deduplication keys or join state before replays/late events arrive. Too long a TTL retains state and alters outcomes for older events. Distinguish whether TTL is a correctness rule or merely cleanup policy.

### Checkpoints and Recovery

Optimizing checkpoint intervals, async snapshots, or state backends must preserve the consistent cut across source positions, operator state, and sink commits.

Test:

1. Feed a deterministic sequence of inputs.
2. Trigger a checkpoint.
3. Inject additional records and side effects.
4. Kill workers at failure boundaries.
5. Restore from the checkpoint.
6. Compare outputs/state/sinks against a reference execution.
7. Verify replays neither lose nor duplicate side effects beyond delivery contracts.

## 12. Caching, Reuse, and Materialization

Caching avoids recomputation while altering freshness and lifecycles.

### Cache Keys

Cache keys must capture every factor affecting output: input identity/content version, tenant/security scope, schema/model/config version, reference data version, locale/time zone if relevant, and operation parameters.

Omitting tenant or version can serve results from the wrong context.

### Invalidation and TTL

Verify:

- How caches invalidate when source data changes.
- When TTL timers start.
- Whether stale-while-revalidate is allowed by contract.
- Whether concurrent misses use single-flight.
- Whether errors get cached.
- Whether evictions impact correctness.

### Pure Computation vs. Side Effects

Reuse results only from pure computations or operations with explicit idempotency contracts. Never cache charging a payment, sending an email, or writing an audit record as if they were pure calculations.

### Differential Cache Tests

Compare cache disabled, cold cache, warm cache, expired cache, and invalidated cache. Outputs must satisfy freshness contracts across every state.

## 13. Side Effects, Retries, and Delivery Semantics

Optimizations can change how many times an operation runs: fusion shifts retry boundaries; batching retries groups; parallel execution runs operations concurrently; caching/reuse skips calls; checkpoints/replays redeliver records.

### Side-Effect Ledgers

In tests, use a fake sink recording event ID, operation name, idempotency key, attempt, commit outcome, and timestamp/sequence. Compare ledgers between original and optimized implementations.

### Exactly-Once Effects

Exactly-once effects require coordinating source offsets, operator state, transactions, or idempotent sinks. Adding checkpoints alone does not automatically ensure external APIs execute once.

### Retry Semantics

Test failures before commit, after commit with lost response, and before source ACK. Retries carrying the same idempotency key must preserve contract outcomes. Never use HTTP call counts as a proxy for committed side effects.

## 14. Error Semantics and Cancellation

Optimizations must preserve policies for invalid records, parse/validation errors, transient dependency failures, permanent failures, ambiguous timeouts, caller cancellations, and executor rejections.

### Exception Boundaries

Fusion or filter pushdown can prevent an exception from firing when a record gets skipped early. If the contract requires every input to be validated/audited, that optimization is not equivalent.

### Cancellation

In fan-outs, one failing branch may cancel sibling branches. Verify whether already-committed side effects are compensated/reconciled, cancelled futures release permits/resources, unprocessed records replay properly, parent operations terminate with expected statuses, and partial results are suppressed or emitted appropriately.

## 15. Determinism and Numerical Semantics

Graphs can produce logically equivalent outputs that differ bitwise due to floating-point summation order, wall-clock timestamps, RNGs, hash-map iteration orders, concurrent updates, locales/time zones, rounding, and overflows.

### Choosing the Right Oracle

| Data/Result Type | Recommended Oracle |
|---|---|
| Non-overflowing integers | Exact equality |
| BigInteger | Exact equality |
| Monetary decimals | Exact decimal with explicit scale/rounding contract |
| Floating point | Absolute/relative tolerance or deterministic reduction |
| Unordered output | Multiset equality |
| Ordered stream | Sequence equality |
| Event-time aggregate | Compare window, timestamp, trigger, and late outputs |
| External effects | Compare committed effect ledger |

Do not widen tolerances loosely to hide bugs. Tolerances must come from business requirements and numerical error analysis.

## 16. Equivalence Testing Toolkit

### Differential Testing

Run identical fixtures through original and optimized implementations:

~~~mermaid
flowchart TD
    I["Same input + same context"] --> A["Reference implementation"]
    I --> B["Optimized implementation"]
    A --> X["Canonicalize by contract"]
    B --> Y["Canonicalize by contract"]
    X --> C["Compare output/state/effects"]
    Y --> C
~~~

References should be simple, clear, and unoptimized. Avoid sharing the exact same code path between both implementations so a bug cannot hide identically in both.

### Property-Based Testing

Generate diverse valid inputs covering empty inputs, duplicate events, null/optional schema fields, boundary amounts/times, key skew, tiny/huge records, late events, empty partitions, and partial trailing batches.

Check invariants across all generated cases. Log seeds to reproduce failures.

### Metamorphic Testing

When exact expected outputs are hard to specify, transform inputs via known relations:

- Splitting into partitions then merging must preserve sums for associative aggregates.
- Adding records guaranteed to be filtered out must not change outputs.
- Running the same graph with different batch sizes leaves contract outputs unchanged.
- Varying parallelism leaves output multisets unchanged when ordering is unguaranteed.
- Replaying the same events does not increase side effects when sinks are idempotent.

### Stateful / Model-Based Testing

For stateful operators, a small reference model can execute sequentially. Compare state transitions and outputs after every event, not only at the very end.

### Fault Injection

Inject failures before queue insertion, after operator state updates, before/after checkpoints, after remote commit before response, after sink commit before source ACK, during rebalances/rescales, and during cancellation/shutdown.

## 17. Java 17: Differential Test for Filter Pushdown

The example below assumes the contract: all valid orders arrive on the `orders` topic, which may also hold invalid records. Topic prefiltering is a superset, while the final business filter stays intact. The parser is pure and returns `Optional.empty()` for malformed payloads.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

record Event(String topic, String payload) {
    Event {
        java.util.Objects.requireNonNull(topic);
        java.util.Objects.requireNonNull(payload);
    }
}
record Order(String id, long amount) {}

final class OrderPipeline {
    static Optional<Order> normalize(Event event) {
        String[] fields = event.payload().split("\\|", -1);
        if (fields.length != 2 || fields[0].isBlank()) {
            return Optional.empty();
        }
        try {
            return Optional.of(new Order(
                fields[0],
                Long.parseLong(fields[1])
            ));
        } catch (NumberFormatException invalidAmount) {
            return Optional.empty();
        }
    }

    static boolean eligible(Order order) {
        return order.amount() > 0;
    }

    static boolean mayBeOrder(Event event) {
        // Contract: all valid orders are published to the orders topic.
        return event.topic().equals("orders");
    }

    static List<Order> reference(List<Event> events) {
        return events.stream()
            .map(OrderPipeline::normalize)
            .flatMap(Optional::stream)
            .filter(OrderPipeline::eligible)
            .toList();
    }

    static List<Order> optimized(List<Event> events) {
        return events.stream()
            .filter(OrderPipeline::mayBeOrder)
            .map(OrderPipeline::normalize)
            .flatMap(Optional::stream)
            .filter(OrderPipeline::eligible)
            .toList();
    }
}

class FilterPushdownEquivalenceTest {
    @Test
    void optimizedPipelineMatchesReference() {
        List<Event> events = List.of(
            new Event("orders", "o-1|100"),
            new Event("orders", "o-2|-10"),
            new Event("orders", "invalid-payload"),
            new Event("telemetry", "cpu|not-a-number"),
            new Event("orders", "o-3|250")
        );

        assertTrue(events.stream()
            .filter(event -> OrderPipeline.normalize(event)
                .map(OrderPipeline::eligible)
                .orElse(false))
            .allMatch(OrderPipeline::mayBeOrder));

        assertEquals(
            OrderPipeline.reference(events),
            OrderPipeline.optimized(events)
        );
    }
}
~~~

This test proves output sequences match on the fixture and checks the prefilter invariant. In production projects, add generated cases verifying the topic contract is never breached. If a valid order can arrive on another topic, this prefilter is unsafe.

## 18. Verifying Aggregations and Parallel Reductions

For aggregates, tests should compare sequential folds, per-partition partial aggregates, merges across varied orders, empty partitions, single-record partitions, boundary values, overflows, and rounding.

### Averages

Never merge partition averages by averaging the averages if partition sizes differ. Merge `(sum, count)` pairs and compute `sum / count`.

### Floating Point

Run across multiple partition layouts and check against defined tolerances. If bitwise reproducibility is needed, enforce fixed reduction orders or suitable numerical algorithms.

### Distinct and Top-N

Partial distinct must merge sets or sketches per chosen semantics. Approximate distinct requires explicit error bounds. Local top-N must retain enough candidates so final merges never drop global top-N items; test with one partition holding many top values.

## 19. Verifying Ordering, Time, and State

### Ordering

Test per-key sequences and global ordering separately. Never canonicalize by sorting if sorting hides an ordering contract violation.

### Event Time

Build fixtures with events right before watermarks, right on window boundaries, arriving late within allowed lateness, arriving after cleanup/TTL, and with skewed or missing timestamps.

Compare window outputs, timestamps, trigger counts, and late-data routing.

### State

Snapshot state after every significant transition. Feed the same sequence to reference and optimized graphs and compare existing keys, values/counters, timers, window memberships, deduplication markers, and TTL/cleanup results.

### Rescaling and Restoring

If an optimization alters partition counts or state backends, test taking savepoints/checkpoints from the old plan and restoring onto the new plan. Verify state ownership, key-group mappings, and replay boundaries.

## 20. Benchmarking After the Correctness Gate

Never benchmark an optimized implementation before correctness tests pass.

### Workflow

1. Run reference and optimized versions on identical input snapshots.
2. Verify outputs/state/effects against the contract.
3. Use warm-ups and multiple measurement runs.
4. Hold JVM, heap, CPU quotas, parallelism, and external dependencies constant.
5. Measure throughput, p50/p95/p99, allocations, GC, queue depth, and shuffled bytes.
6. Test representative workloads plus edge cases.
7. Repeat across varying concurrency/batch/partition settings.
8. Archive versions, configs, seeds, and datasets for reproducibility.

### Performance Is More Than Throughput

An optimization can boost throughput while worsening p99 latency via batch waits, increasing memory via more in-flight requests, bloating state/checkpoints, raising retries or DLQ rates, inflating sink CPU, or hurting freshness.

Set multi-dimensional acceptance criteria and keep safety margins.

### Shadow / Canary Rollout

In production:

- Shadow graphs consume identical inputs without emitting side effects.
- Compare outputs or aggregate invariants.
- Canary a controlled share of traffic.
- Monitor errors, latency, duplicates, state, and resources.
- Maintain rollback triggers if invariants or SLOs breach.

Never run two graphs in parallel if both execute payments, notifications, or non-idempotent side effects.

## 21. Symptoms That an Optimization Changed Semantics

| Symptom | Possible Cause |
|---|---|
| Records vanish after filter pushdown | Prefilter is not a superset |
| Totals differ after parallel aggregation | Non-associative op, overflow, or rounding |
| Output order shifts | Parallel completion or repartitioning |
| Per-key state corrupts | Key serialization/hash/partition mapping changed |
| Windows miss late events | Watermark/allowed lateness/TTL changed |
| Duplicate side effects | Retry/batch/checkpoint boundaries shifted |
| Audit records drop | Fusion/reuse skipped side-effecting function |
| Cache returns stale data | Key lacks version or invalidation broke |
| Error count drops suspiciously | Invalid records filtered before validation |
| p99 climbs despite higher throughput | Batch wait, queues, or in-flight grew |
| Tests pass only after sorting output | Ordering bug masked |
| Benchmark runs faster but sink counts differ | Work dropped or side effects skipped |

## 22. Practice Exercises

### Exercise 1 — Filter Pushdown

Original graph maps then filters. State the conditions required to push the filter ahead of map. Construct a counterexample where map has a side effect or can throw.

### Exercise 2 — Partial Averages

Two partitions have averages of 10 over 100 records and 30 over 10 records. Compute the true global average and show why averaging the two averages is wrong.

The true global average is (10 × 100 + 30 × 10) / (100 + 10) = 1300 / 110 ≈ 11.82. The unweighted mean of the two partition averages is 20, which is wrong because the partitions have unequal record counts.

### Exercise 3 — Floating-Point Reduction

Explain why parallel sums can differ from sequential sums. Propose oracles and tolerances for scientific vs. financial problems.

### Exercise 4 — Operator Fusion

Fusing three operators raises throughput while error metrics drop sharply. Determine whether errors were eliminated, exception boundaries shifted, or instrumentation was lost.

### Exercise 5 — Repartitioning

You swap hash partitioners and raise parallelism. Design tests proving per-key ordering and state restore remain intact.

### Exercise 6 — Batch Partial Failures

A sink receives a 100-record batch, commits 97, and times out. Design retries/idempotency and side-effect ledger tests.

### Exercise 7 — Window Optimization

You shrink state by shortening TTL. Build tests for events arriving right before/after watermarks and after TTL cleanup.

### Exercise 8 — Caching/Reuse

A normalization step is shared across two branches. Define the cache key, context version, and tests proving stale results or shared mutable objects never occur.

### Pre-Acceptance Checklist for Optimizations

- Does the contract specify outputs, multiplicity, ordering, time, state, errors, and side effects?
- Is the reference implementation simple and independent from the optimized implementation?
- Does predicate pushdown have a superset proof and preserve error semantics?
- Does projection retain fields needed for keys, time, deduplication, audits, and downstream?
- Does fusion preserve retry/error/resource boundaries?
- Are aggregates associative, commutative, and equipped with proper identities?
- Do parallelism/repartitioning preserve ordering and state ownership?
- Does batching preserve partial-failure, idempotency, and ACK semantics?
- Do windows/watermarks/TTLs/checkpoints preserve recovery contracts?
- Do cache keys/versions/invalidation guarantee freshness?
- Does a side-effect ledger prove zero lost or duplicated operations?
- Have differential/property/metamorphic/stateful tests run on edge cases?
- Does fault injection cover commits, replays, cancellations, and restores?
- Did the correctness gate pass before benchmarking?
- Do benchmarks measure latency, memory, GC, queues, state, and errors alongside throughput?
- Do shadow/canary rollouts enforce invariant checks and rollback criteria?

A dataflow optimization is worthwhile only when it cuts execution cost while honoring the pipeline's contract. Define observable semantics upfront, verify safety conditions for every transformation, test against a reference across multiple test strategies, and benchmark only after the correctness gate passes. This discipline separates genuine optimizations from pipelines that run faster only by skipping required work.
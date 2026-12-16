# Property-Based and Invariant Testing Across Diverse Inputs

A dataflow pipeline typically handles countless combinations of data, arrival orders, partitioning schemes, and operational states. Testing with a handful of fixed examples can confirm a specific scenario, but it rarely uncovers bugs that surface only when keys are skewed, events arrive late, batches split differently, or partial results merge in a different order.

Property-based testing offers a complementary approach: instead of supplying one chosen input and asserting one known output, we describe a **property the program must preserve for all valid inputs**, then generate many inputs to challenge that property. When a failure is found, the framework can shrink the input down to a simpler case for easy reproduction and debugging.

In dataflow, properties usually stem from graph semantics: aggregations must conserve totals, partitioning must not alter results, data from two windows must not mix, publishers must not emit beyond demand, retries must not duplicate side effects, and recovery from a checkpoint must match continuous execution on the same input.

This lesson belongs to the **Testing** chapter of the DATAFLOW_PROGRAMMING module. It focuses on property-based testing, generators and shrinking, algebraic laws of aggregations, metamorphic/differential testing, graph invariants, windows, backpressure, concurrency, retry/recovery, and Java 17 examples with jqwik.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish example-based testing from property-based testing.
2. Write test properties grounded in transformation and dataflow graph contracts.
3. Generate valid, diverse data distributions including empty inputs, boundaries, duplicates, hot keys, and late events.
4. Use shrinking to find the smallest failing input.
5. Verify associativity, identity, commutativity, and partition invariance of aggregations.
6. Apply metamorphic testing when expected outputs are hard to compute directly.
7. Compare pipeline results against a sequential reference model.
8. Verify key isolation, window boundaries, conservation, and ordering.
9. Verify demand, signal serialization, and cancellation in Reactive Streams.
10. Test retries, checkpoints, and replay with state-machine or model-based testing.
11. Write reproducible concurrency tests instead of relying on sleep.
12. Organize property tests in CI and manage seeds, try counts, and runtimes.

## 2. Example-based vs. property-based testing

Example-based testing selects a concrete input and checks the expected result:

~~~java
@Test
void sumsTwoOrdersForOneStore() {
    List<Order> orders = List.of(
        new Order("O-1", "S-01", 100),
        new Order("O-2", "S-01", 200)
    );

    assertEquals(
        Map.of("S-01", 300L),
        aggregate(orders)
    );
}
~~~

This test is useful because it is readable and documents a business example. However, it does not test:
- Empty input.
- A store with thousands of orders.
- Many stores and skewed key distributions.
- Varying record orderings.
- Data split across multiple partitions.
- Values near integer limits.
- Duplicated or retried records.

Property-based testing states a general rule. For instance: the per-store aggregate does not depend on how the input is split into partitions, provided the merge operation satisfies its contract.

| Testing approach | Inputs | What is verified |
| --- | --- | --- |
| Example-based | A few selected examples | Specific outcomes of each example |
| Property-based | Many automatically generated inputs | A general property across the input domain |
| Metamorphic | Related inputs and transformations | Relationship between outputs before/after transformation |
| Differential | Same input run through two implementations | The two results must be equivalent |
| Model-based | Sequences of actions on a state machine | Implementation conforms to the state model |

These approaches complement one another. Property-based testing does not make example-based testing obsolete; critical business examples still warrant dedicated tests.

## 3. A property is a testable contract

A property should clearly specify:

1. Valid input domain.
2. Preconditions or assumptions.
3. Outcome or relation that must hold.
4. Comparison method.
5. Arithmetic, temporal, or state bounds.

Example for a total-amount aggregate:

- Input is a list of orders with non-negative amounts whose sum stays within `long` bounds.
- Each order is counted exactly once.
- Output is a map from `storeId` to total amount.
- The sum of output values equals the sum of input amounts.
- Reordering or repartitioning does not alter the resulting map.

A property is not a vague claim like "the pipeline is always right." It must be expressed as a condition a test runner can check.

~~~mermaid
flowchart TD
    G["Generator creates input"] --> P["Run implementation"]
    P --> A["Evaluate property"]
    A -->|"Pass"| N["Generate next input"]
    A -->|"Fail"| S["Shrink counterexample"]
    S --> R["Save seed and regression case"]
    R --> N
~~~

### 3.1. Preconditions must reflect the contract

If an aggregate supports only non-negative amounts, the generator must generate data within that domain. If you want to test overflow, write a separate property verifying the system reports an error or uses a wider numeric type per policy.

Never let a generator produce out-of-contract inputs and then conclude the implementation is buggy when it rejects them by design.

Conversely, do not constrain generators so tightly that risky cases never appear. The input domain should include valid boundary cases as well as invalid inputs the API must reject.

## 4. Generators: producing data with intent

Generators determine which scenarios a property test explores. A good generator produces diverse data while preserving required structural validity.

For dataflow, generated data can include:
- Business records: Order, Payment, SensorEvent.
- Keys: storeId, customerId, partitionKey.
- Timestamps: right at window boundaries, before/after watermarks, late events.
- Distributions: uniform, skewed, single hot key, many rare keys.
- Histories: duplicate events, reordered events, retries, and failures.
- Graph configurations: partition counts, parallelism, buffer capacities.
- Operation sequences: request, cancel, checkpoint, restart.

### 4.1. Covering critical sizes

List generators should produce:
- Empty lists.
- Single elements.
- Sizes right at batch boundaries.
- Sizes larger than a single partition.
- Many records sharing one key.
- Every record having a distinct key.
- Duplicate event IDs.
- Zero values and values near limits.

Do not generate only uniformly sized lists. Size distributions should include small, medium, and large cases.

### 4.2. Generating skewed data

Real-world data is rarely uniformly distributed. For instance, one store may account for most orders. If a generator distributes keys uniformly, tests may miss hot-key bottlenecks or distribution-dependent bugs.

You can generate distinct profiles:
- Uniform: all keys have roughly equal probability.
- Zipf-like: a few keys appear frequently.
- Single hot key: most records belong to one key.
- High cardinality: almost every record has its own key.
- Empty partition: some partitions receive zero records.

### 4.3. Generating timestamps around boundaries

For a one-minute window, critical timestamps are:
- Just before the window boundary.
- Exactly on the boundary.
- Just after the boundary.
- Before the watermark.
- After the watermark but within allowed lateness.
- Beyond allowed lateness.

Generating random timestamps across an entire day will rarely hit exact boundaries where off-by-one bugs hide.

## 5. Shrinking: minimizing failing inputs

When a property fails, the framework can attempt to reduce the input to find a smaller case that still violates the property. This process is called shrinking.

For example, a test might fail with:
- 800 orders.
- 23 stores.
- 12 partitions.
- Several duplicate events.

Shrinking might narrow this down to:
- 3 orders.
- 2 stores.
- 2 partitions.
- One specific duplicate causing the wrong result.

Minimal inputs make root-cause diagnosis much faster and turn failures into clean regression tests.

### 5.1. Generators must support meaningful shrinking

A generator that builds complex objects from random bytes and parses them into events can be hard to shrink. It is better to construct objects from fields with clear domains:
- IDs drawn from a small set of strings.
- Amounts within a bounded numeric range.
- Timestamps built from offsets around boundaries.
- Keys drawn from a finite set to encourage collisions/skew.

If cross-field invariants exist, the generator must preserve them during shrinking. For example, `endTime` must exceed `startTime`; shrinking both fields independently can yield invalid inputs.

### 5.2. Retaining counterexamples

When a property fails, save:
- Seed or framework replay information.
- Shrunk input.
- Code version and configuration.
- Partition count, parallelism, and scheduler settings.
- Failure message and stack trace.

Then add a fixed regression test if the bug is business-critical.

## 6. Checking algebraic laws of aggregations

Distributed aggregations often compute partial results and merge them. Because the runtime may split inputs in various ways, the merge operation must satisfy the algebraic laws demanded by the semantics.

### 6.1. Associativity

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Associativity allows changing how partial results are grouped without altering the final result.

Example for sum:
- `(10 + 20) + 30 = 10 + (20 + 30)`.
- Count has the same property assuming no overflow.
- Min/max can merge via min/max with an appropriate identity.

### 6.2. Identity

An element e is an identity when:

\[
a \oplus e = e \oplus a = a
\]

Examples:
- Sum: 0.
- Count: 0.
- Concatenation: empty string, though concatenation order must still be preserved.
- Set union: empty set.

A wrong identity can break results on empty partitions or when the runtime initializes accumulators.

### 6.3. Commutativity

\[
a \oplus b = b \oplus a
\]

Commutativity is useful when partial results arrive in different orders. If an operation is non-commutative, the runtime must preserve order or partial states must carry enough metadata to reconstruct order.

### 6.4. Idempotency is a separate law

\[
a \oplus a = a
\]

Idempotency ensures repeating the same operation does not change the result. Sum is not idempotent: adding the same partial result twice doubles the total.

Thus, associativity and commutativity do not automatically protect an aggregate from duplicates. Retries require event identity, deduplication, or transactional sinks per contract.

### 6.5. Floating-point needs its own policy

Floating-point addition can differ slightly depending on order due to rounding. Property tests should not compare `double` with strict equality by default if the algorithm permits rounding variance.

Choose a policy:
- Compare within an explicit tolerance.
- Use `BigDecimal` with explicit scale/rounding.
- Use integer units if the value domain fits.
- Use a deterministic algorithm if bit-for-bit reproducibility is required.

## 7. Java 17 and jqwik: testing partition invariance

jqwik is a property-based testing framework integrated with the JUnit Platform. The example below checks that total revenue per store remains unchanged when the input is split into multiple partitions and merged.

~~~mermaid
flowchart LR
    I["Same generated input"] --> A["Sequential reference"]
    I --> B["Partition 1..N"]
    B --> C["Local partial aggregates"]
    C --> D["Merge partials"]
    A --> E["Compare maps"]
    D --> E
~~~

In your test scope, add the jqwik dependency compatible with your project's JUnit Platform build. The example uses common jqwik APIs: `@Property`, `@ForAll`, `@Provide`, and `Arbitraries`.

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.constraints.IntRange;
import net.jqwik.api.constraints.LongRange;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AggregationProperties {
    record Order(String id, String storeId, long amountCents) {}

    @Provide
    Arbitrary<List<Order>> orders() {
        return Arbitraries.integers()
            .between(0, 10_000)
            .list()
            .ofMinSize(0)
            .ofMaxSize(200)
            .map(amounts ->
                IntStream.range(0, amounts.size())
                    .mapToObj(index ->
                        new Order(
                            "O-" + index,
                            "S-" + (index % 7),
                            amounts.get(index)
                        )
                    )
                    .toList()
            );
    }

    static Map<String, Long> aggregateSequential(List<Order> orders) {
        Map<String, Long> totals = new HashMap<>();

        for (Order order : orders) {
            totals.merge(
                order.storeId(),
                order.amountCents(),
                (left, right) -> Math.addExact(left, right)
            );
        }

        return totals;
    }

    static Map<String, Long> aggregateByPartition(
            List<Order> orders,
            int partitionCount) {

        if (partitionCount < 1) {
            throw new IllegalArgumentException(
                "partitionCount must be positive"
            );
        }

        List<Map<String, Long>> partials = new ArrayList<>();
        for (int i = 0; i < partitionCount; i++) {
            partials.add(new HashMap<>());
        }

        for (int index = 0; index < orders.size(); index++) {
            Order order = orders.get(index);
            int partition = index % partitionCount;

            partials.get(partition).merge(
                order.storeId(),
                order.amountCents(),
                (left, right) -> Math.addExact(left, right)
            );
        }

        Map<String, Long> result = new HashMap<>();

        for (Map<String, Long> partial : partials) {
            partial.forEach((storeId, sum) ->
                result.merge(
                    storeId,
                    sum,
                    (left, right) -> Math.addExact(left, right)
                )
            );
        }

        return result;
    }

    @Property(tries = 300)
    void resultDoesNotDependOnPartitionCount(
            @ForAll("orders") List<Order> orders,
            @ForAll @IntRange(min = 1, max = 16) int partitionCount) {

        assertEquals(
            aggregateSequential(orders),
            aggregateByPartition(orders, partitionCount)
        );
    }

    @Property
    void totalIsConserved(@ForAll("orders") List<Order> orders) {
        long inputTotal = orders.stream()
            .mapToLong(Order::amountCents)
            .sum();

        long outputTotal = aggregateSequential(orders)
            .values()
            .stream()
            .mapToLong(Long::longValue)
            .sum();

        assertEquals(inputTotal, outputTotal);
    }

    @Property
    void sumIsAssociative(
            @ForAll @LongRange(min = 0, max = 1_000_000) long a,
            @ForAll @LongRange(min = 0, max = 1_000_000) long b,
            @ForAll @LongRange(min = 0, max = 1_000_000) long c) {

        long left = Math.addExact(Math.addExact(a, b), c);
        long right = Math.addExact(a, Math.addExact(b, c));

        assertEquals(left, right);
    }

    @Property
    void zeroIsIdentity(
            @ForAll @LongRange(min = 0, max = Long.MAX_VALUE) long value) {

        assertEquals(value, Math.addExact(value, 0));
        assertEquals(value, Math.addExact(0, value));
    }

    @Property
    void groupedResultDoesNotDependOnInputOrder(
            @ForAll("orders") List<Order> orders) {

        List<Order> reversed = new ArrayList<>(orders);
        Collections.reverse(reversed);

        assertEquals(
            aggregateSequential(orders),
            aggregateSequential(reversed)
        );
    }
}
~~~

The generator caps orders at 200 and amounts at 10,000 cents, so the total in this example cannot overflow `long`. This is an intentional precondition so the properties focus on partitioning. Overflow must be verified by a dedicated property.

### 7.1. What are these properties proving?

- `resultDoesNotDependOnPartitionCount`: splitting input across 1 to 16 partitions does not alter the result.
- `totalIsConserved`: input total equals output total after grouping.
- `groupedResultDoesNotDependOnInputOrder`: reversing record order does not alter the aggregate map because addition is commutative within the chosen numeric range.

This is a local example simulating partial aggregation. It does not yet test network shuffles, worker failures, or real concurrency; those layers require dedicated tests.

## 8. Metamorphic testing when expected outputs are hard to know

Sometimes it is not easy to write an oracle that computes exact outputs for large inputs. Metamorphic testing verifies the relationship between the output on an original input and the output after a meaningful input transformation.

Examples for keyed aggregation:

| Input transformation | Output relation to preserve |
| --- | --- |
| Reverse record order | Sum map by key is unchanged |
| Split input into small batches and merge | Result equals processing the whole input |
| Add a record with amount 0 | Total is unchanged; key may appear depending on semantics |
| Add a record for a new key | Only that key's output changes |
| Reorder partitions | Result is unchanged if merge is commutative |
| Add a duplicate event | Result increases per contract or stays unchanged if stage deduplicates by event ID |

Not every transformation must leave outputs identical. Tests must specify the exact expected relation.

### 8.1. Normalization idempotency example

If `normalize` is a string normalization function, you can test:

\[
normalize(normalize(x)) = normalize(x)
\]

For instance, trimming and canonicalizing codes should not continue changing on a second pass. If `normalize` has different semantics, do not apply this property mechanically.

### 8.2. Batch-boundary invariance

A batch pipeline may receive the same input set as:
- A single batch.
- Many small batches.
- Randomly sized batches.

If the transformation does not depend on batch boundaries, final results must be equivalent. This property catches accumulators that reset improperly or partial states merged incompletely.

## 9. Differential testing with a reference model

Differential testing runs the same input through two independent implementations and compares their outputs.

Example:
- Reference model: sequential processing in a simple loop.
- Implementation under test: parallel processing across partitions.
- Both receive the exact same event list.
- Results are canonicalized before comparison.

The reference model should be simple and easy to inspect. Never copy the implementation's algorithm verbatim into the reference, or both sides may share the same bug.

### 9.1. Reference model for windows

You can write a simple model:
1. Assign events to windows using an explicit formula.
2. Group by key and window.
3. Compute aggregates sequentially.
4. Compare against the actual pipeline's output.

Tests generate events near boundaries, late events, and reordered events. If a distributed pipeline triggers multiple times, normalize panes/updates into the final result matching sink semantics before comparing.

### 9.2. Reference model for state machines

For stateful operators, the model maintains a small in-memory state and applies each event by business rules. After each event, compare the implementation's state/output against the model.

The model need not be fast; it needs to be understandable, semantically independent, and accurate across the generated input domain.

## 10. Checking graph and transformation invariants

A dataflow graph can verify many properties beyond its final output.

### 10.1. Filter

If a filter drops invalid records:
- Every output must satisfy the predicate.
- Outputs must be a subset of inputs by event identity.
- Valid records are neither dropped nor duplicated if the contract specifies exactly one output.
- Order is preserved if the transformation has an order-preserving contract.

### 10.2. Map and flatMap

For map:
- Output count equals input count when there are no drops/errors.
- Each output corresponds to the right input.
- Input payloads are not mutated if the contract requires immutability.

For flatMap:
- Each input may yield zero or many outputs.
- Total output count must fall within bounds defined by the generator or contract.
- Relative sub-order must be right if the API promises ordering.

### 10.3. Conservation law

At a boundary after the pipeline has drained, you can verify:

\[
accepted = emitted + filtered + failed
\]

This formula holds only if the three groups are mutually exclusive and cover all accepted events. In pipelines with buffers or retries, distinguish:
- Logical event count.
- Processing attempt count.
- In-flight event count.
- Duplicate delivery count.

While a pipeline is running, in-flight/buffered events must be accounted for. Do not use a naive formula without defining metric semantics first.

### 10.4. Key isolation

An event with key A must never alter the aggregate state of key B. A property test can:
- Generate two event sets with disjoint keys.
- Run them separately and together.
- Compare per-key state/output.
- Add events for A and confirm B's output does not change.

## 11. Testing partitioning and skew

A distributed pipeline may yield correct results yet perform terribly under skewed keys. Property testing can verify both correctness and structural bounds.

Properties to consider:
- Every record with the same key routes according to the defined partitioning rule.
- Aggregate results remain invariant as partition count changes.
- Empty partitions do not lose identity or yield wrong outputs.
- Hot keys do not alter results.
- High cardinality does not exceed configured state bounds.
- Two-level salting produces results equivalent to aggregating by the original key when the merge allows it.

Do not enforce absolute wall-clock runtime assertions in CI property tests, since performance depends on the host machine. You can check partial counts, key counts, state sizes, and logical limits; performance benchmarks belong in a dedicated environment.

## 12. Testing windows and event time

Windowing is a frequent source of bugs because timestamps, boundaries, watermarks, and late-data policies interact.

For fixed windows of length W and offset O, define the exact timestamp-to-window assignment rule. Test points:
- Timestamps just before a boundary.
- Timestamps right on a boundary.
- Timestamps just after a boundary.
- Negative or special epoch timestamps if the domain permits them.
- Events arriving before/after the watermark.
- Events arriving within and outside allowed lateness.

### 12.1. Window isolation

Events belonging to window A must not be added to window B. Changing an event's timestamp while keeping its key must move its contribution only between windows according to the defined rule.

### 12.2. Watermark monotonicity

A source's watermark normally advances forward according to runner semantics. Property tests can verify the model never moves watermarks backward and handles late events per policy.

Never assume a watermark is an absolute point after which no older events arrive. Systems must test allowed lateness and late-data handling.

### 12.3. Triggers and panes

A window may emit multiple panes. The property must specify whether to compare:
- Each pane individually.
- The final result after merging updates.
- Deltas between panes.
- Upserted snapshots per key/window.

If the sink stores snapshots but the test sums snapshots as deltas, expected results will be wrong. Tests must match the actual output semantics.

## 13. Testing backpressure and demand

For Flow/Reactive Streams, you can check invariants:

1. Total `onNext` signals never exceed granted demand.
2. `request(n)` with positive `n` increases demand per contract.
3. `request(0)` or negative requests trigger `onError` per contract.
4. No `onNext` after a terminal signal.
5. Only one terminal signal is emitted.
6. Callbacks on the same subscriber never overlap.
7. `cancel` causes the publisher to stop emitting within a reasonable bound.
8. Buffers do not exceed capacity if the publisher promises bounded buffering.

### 13.1. Trace-based demand checking

Generate an action sequence:
- `request(2)`.
- Publisher receives one item.
- `request(1)`.
- Publisher receives two more items.
- `cancel`.
- Producer continues submitting.

The model tracks remaining demand after each action. The implementation must never emit beyond requested counts and must honor cancellation.

### 13.2. Checking callback serialization

Use a counter incremented upon entering a callback and decremented upon exit. Record the maximum concurrent callbacks; the property is that the maximum never exceeds 1 for a single subscriber.

Use barriers/latches so multiple producers start simultaneously. Do not use `sleep` to try to induce a race, because results depend on the scheduler and test host.

## 14. Testing retries, duplicates, and idempotency

A pipeline may receive the same event multiple times due to retries, redeliveries, or replay. Properties must come from the stage contract:

- If a stage deduplicates by `eventId`, logical output events do not increase when the same event is resent.
- If a stage is a pure sum, duplicates will increase the sum; that is not a bug in sum.
- If a sink supports idempotent upsert, writing the same `eventId` repeatedly yields the same final state.
- If a sink uses deltas, duplicates must be deduplicated or transactionally guarded.

### 14.1. Retries must not be confused with exactly-once

Property tests can generate a trace:
- Process event.
- Simulate timeout before ack.
- Replay event.
- Commit result.
- Restart worker.

Final outcomes must match the designed guarantee. You cannot demand end-to-end exactly-once if sources/sinks or external side effects lack the corresponding mechanisms.

### 14.2. Idempotency keys

An idempotency key should be stable across retries and independent of worker instances. If the key changes on every retry, deduplication cannot recognize the same logical operation.

Tests should vary:
- Worker ID.
- Retry count.
- Processing order.
- Batch boundary.
While keeping the logical event ID constant to verify idempotency.

## 15. Testing checkpoints and recovery

Checkpoint/recovery can be tested by comparing two scenarios:
1. Run the entire input continuously.
2. Run part of it, take a checkpoint, restart from the checkpoint, and run the remainder.

Final results must be equivalent if the checkpoint contract guarantees it.

### 15.1. Failure points to exercise

- Before processing an event.
- After updating state but before checkpoint commit.
- After reading a source offset but before sink commit.
- After sink write but before ack.
- During restore.
- When state schemas or partition counts change.

Not every system guarantees identical behavior at every failure point. Tests must reflect the actual transaction/checkpoint semantics.

### 15.2. State migration

If the state schema changes, property tests should:
- Build old state from inputs.
- Serialize using the old schema.
- Migrate/restore into the new schema.
- Continue processing the same input suffix.
- Compare against running from scratch with the new schema.

This tests that migration preserves state meaning, not merely that bytes parse.

## 16. Model-based testing for action sequences

A stateful operator or publisher can be modeled as a small state machine.

Example subscription states:
- NEW.
- SUBSCRIBED.
- ACTIVE.
- CANCELLED.
- COMPLETED.
- FAILED.

Actions:
- `subscribe`.
- `request(n)`.
- `onNext`.
- `cancel`.
- `close`.
- `fail`.

The generator produces sequences of valid or intentionally invalid actions. After each action, the test compares implementation state against the model.

### 16.1. Subscription invariant examples

- `onSubscribe` occurs only before any other signals.
- After `CANCELLED`, no new `onNext` signals are emitted per contract.
- After `COMPLETED`/`FAILED`, no subsequent signals occur.
- Demand is non-negative and emissions never exceed demand.
- Terminal signals occur at most once.

Model-based testing is especially valuable when bugs depend on the ordering of `request`/`cancel`/`close` across multiple threads.

## 17. Reproducible concurrency testing

Random thread scheduling is insufficient to prove thread safety. Passing many times without hitting a race does not prove no race exists.

Techniques:
- `CountDownLatch` or `CyclicBarrier` to synchronize start points.
- Executors with small worker counts to expose starvation.
- Controlled executors to decide which task runs next.
- Atomic counters to detect callback overlap.
- Repeated stress tests across multiple seeds.
- JCStress or specialized tools when testing memory models/concurrency primitives.

Do not use `Thread.sleep` to guess when a task has run. Use latches, future completion, or observable hooks.

### 17.1. Testing a specific invariant

Example for subscriber callbacks:
- Create multiple producers.
- Hold them at a barrier.
- Release all to submit simultaneously.
- Subscriber increments an active callback counter on entry.
- Subscriber decrements the counter in `finally`.
- After the terminal signal, assert max active equals 1.

This verifies serialization. It does not verify business order; to verify order, use sequence numbers and separate assertions.

## 18. Failure injection and chaos-style properties

In addition to input data, you can generate operational faults:
- Random delays.
- Timeouts.
- Exceptions in transforms.
- Sink rejections.
- Source duplicates.
- Worker restarts.
- Out-of-order deliveries.
- Full buffers.
- Cancellations mid-processing.

The goal is not to break the system randomly for fun. Every fault must tie to a contract: how many retries, whether events are preserved, what terminal state results, and whether cleanup runs.

### 18.1. Separating data errors from infrastructure errors

Invalid data can be routed to a dead-letter output. Infrastructure errors may require retries or job failure. Property tests must verify each category is classified properly, rather than turning every exception into a successful fallback.

## 19. Reproducibility, seeds, and CI

Because property-based testing uses generated data, reproducibility is essential.

Record:
- Seed or framework replay token.
- Number of tries.
- Generator version.
- Test code revision.
- Config/partition/parallelism.
- Shrunk counterexample.

### 19.1. Partitioning tests by runtime budget

| Group | When to run |
| --- | --- |
| Unit examples | Every commit |
| Fast property tests | Every commit with moderate try counts |
| Extended property tests | Nightly or dedicated CI |
| Concurrency stress | Nightly, release candidates |
| Integration/recovery | Environments with real brokers/storage or runners |
| Load/benchmark | Dedicated performance environment |

Do not raise try counts indefinitely on every build. Pick an appropriate budget and keep failing seeds for quick replay.

### 19.2. Regression tests from counterexamples

When a property test finds a bug, create a fixed test from the shrunk counterexample. That turns a once-random discovery into a permanent regression check running on every build.

## 20. Anti-patterns in property testing

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Generator emits only trivial inputs | Misses skew, duplicates, and boundaries | Design generators around risk |
| Using randomness without saving seeds | Failures cannot be reproduced | Save replay information |
| Generator creates unintentionally invalid inputs | Failures do not reflect contract | Construct domain objects with invariants |
| Overly vague properties | Unclear what must actually hold | Specify preconditions and postconditions |
| Oracle duplicates the implementation | Both sides can share the same bug | Independent reference model |
| Shrinking breaks invariants | Counterexamples become meaningless | Shrink structurally/within domain |
| Using sleep to test concurrency | Flaky and machine-dependent | Barriers, latches, controlled executors |
| Testing performance in CI unit tests | Noisy environment distortion | Separate benchmarks |
| Confusing duplicates with aggregate bugs | Misinterpreted semantics | Define event identity and retry contracts |
| Comparing floating-point with equals | False failures or missed drift | Tolerances or appropriate numeric types |
| Testing only the happy path | Ignores retries, timeouts, late data | Generate failure traces |
| Unbounded or overly heavy tests | Slow CI and hard maintenance | Budget runs by tier |

## 21. Practice exercises

A pipeline ingests `OrderEvent` records from multiple partitions, filters valid events, aggregates amounts by `(storeId, one-minute window)`, and writes snapshots to a sink. Sources may emit duplicates, out-of-order events, and workers may restart.

Tasks:

1. Write a property verifying total amount does not change when inputs are split across different partition counts.
2. Write a property verifying input reordering does not change aggregate results per key/window.
3. Build a generator where a hot key accounts for 80% of records.
4. Generate timestamps right before, on, and after window boundaries.
5. Write a metamorphic test adding zero-amount events.
6. Distinguish properties for a pure aggregate from properties for an `eventId`-deduplicating stage.
7. Build a sequential reference model to compare against the distributed pipeline.
8. Verify the conservation law after the pipeline drains.
9. Verify the publisher does not emit beyond demand and max concurrent `onNext` equals 1.
10. Generate retry/replay traces and verify sink idempotency by `eventId`.
11. Compare continuous execution against checkpoint-then-restore execution.
12. Design a seed/replay strategy to reproduce counterexamples in CI.

### Reference hints

- Partition invariance requires mergeable aggregate state and unaltered partition keys/windows.
- Reordering preserves results only when merge is order-independent.
- Hot-key generators must enforce an intentional skew distribution rather than uniform key selection.
- Window boundary tests must use exact timestamps matching the framework's inclusive/exclusive semantics.
- Adding zero preserves sums but may introduce new keys if inputs contain previously unseen keys; define the contract before asserting maps.
- Pure sum aggregates are not idempotent; an `eventId` deduplication stage can make replays leave logical results unchanged.
- The reference model should be simple and independent of the implementation under test.
- The conservation law must distinguish accepted, filtered, failed, buffered, and in-flight records.
- Demand tests use request traces; callback overlap tests use barriers and active counters.
- Checkpoint tests compare post-restore state/outputs against continuous execution.
- Save seeds, generator versions, configurations, and shrunk inputs for replay.

## 22. Takeaways

- Property-based testing verifies general rules across many automatically generated inputs.
- A property must define its input domain, preconditions, postconditions, and comparison method.
- Generators must cover empty inputs, boundaries, duplicates, skew, late events, and failure traces.
- Shrinking minimizes counterexamples so bugs are easy to understand and reproduce.
- Distributed aggregates must test associativity, identity, and commutativity per contract; idempotency is a separate law.
- Partition invariance and metamorphic testing catch bugs from batch splitting, reordering, or partial merges.
- Differential testing compares an implementation against an independent reference model.
- Graph invariants include conservation, key isolation, window isolation, ordering, and state lifecycle.
- Reactive Streams require checking demand, terminal signals, callback serialization, and cancellation.
- Retry/checkpoint/recovery require checking logical event identity and sink semantics.
- Concurrency tests should control schedules with barriers/latches instead of relying on sleep.
- Seeds, counterexamples, and generator versions make failures reproducible in CI.

When testing a dataflow graph, identify **which rules must hold regardless of how inputs are partitioned, ordered, retried, or recovered**. Turning those rules into automated properties uncovers bugs in scenarios a fixed example suite rarely reaches.

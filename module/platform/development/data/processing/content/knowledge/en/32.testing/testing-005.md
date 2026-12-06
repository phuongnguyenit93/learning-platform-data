# Testing Invariants with Property-Based Generated Data

## 1. Why Are a Few Fixed Test Cases Insufficient for Data Pipelines?

In the **DATA_PROCESSING** module, we design pipelines to **normalize, filter, transform, join, group, and aggregate** using Java Collections and the Stream API. A pipeline may pass on three illustrative orders yet fail when:

- The input list is **empty**, has a single element, or contains many records with duplicate keys.
- Region codes differ in letter case, whitespace, or are missing values.
- Data is partitioned, reordered, processed in parallel, or re-run after failures.
- Monetary sums approach numeric type limits, some groups never appear, or one group dominates volume.
- A join **multiplies** records, or a filter drops data without being recorded.

*Example-based testing* typically writes fixed input data and fixed expected results. **Property-based testing** expresses **general laws that must hold across an entire family of data**, then uses a **generator** to produce many inputs to challenge those laws. When a property fails, the tool typically attempts **shrinking the counterexample** to find a simpler input that still reproduces the bug.

For example, instead of checking only “three orders sum to 450.000,” we verify:

> For every valid set of orders, **the sum of revenues across all groups must equal the sum of revenues of the input orders**, within defined arithmetic bounds.

This is an **invariant** of grouping when each order belongs to exactly one group and is never dropped, duplicated, or modified in amount.

### Learning Objectives

After this lesson, you can:

1. Distinguish example-based testing, property-based testing, and mathematical proofs.
2. Write invariants with **preconditions** for normalize, filter, map, group, join, and aggregation steps.
3. Generate valid, boundary, and invalid data using generators; understand shrinking, seeds, and reproducibility.
4. Write Java tests using **jqwik** and compare against an independent reference model.
5. Extend this testing approach to parallel streams, batch, stateful/windowed streaming, and distributed processing.

## 2. What Parts Make Up a Property Test?

A good property usually has four parts:

1. **Input domain:** which objects and states are allowed to be generated.
2. **Precondition:** what must hold true before applying the law.
3. **Test action:** invoke the function or pipeline on the generated input.
4. **Postcondition/invariant:** what relationship must hold on the result.

For example, with non-negative integer `amountVnd` and sums not overflowing `long`:

\[
\sum_{k \in K}\operatorname{revenueByRegion}(k)
=\sum_{r \in R}r.\operatorname{amountVnd}
\]

Here `R` is the ordered/potentially repeating collection of input orders; `K` is the set of group keys. This property is **not unconditionally true**: if the pipeline intentionally filters out unpaid orders, the right-hand side must take **the retained orders**; in a one-to-many join, an order could be counted multiple times if not properly deduplicated.

```mermaid
flowchart LR
    G["Generator creates inputs per rules"] --> P["Pipeline under test"]
    G --> O["Oracle / expectation / invariant"]
    P --> C{"Property holds?"}
    O --> C
    C -->|True| N["Generate next case"]
    C -->|False| S["Shrink counterexample"]
    S --> R["Minimal input reproducing bug"]
```

**Important distinction:** a test suite generating 300 cases is not a formal proof that the property holds for every possible input. It raises bug-detection power, especially as the generator explores combinations a test author rarely considers. Confidence depends on property quality, generator quality, and tested range.

## 3. Turning Business Requirements into Invariants

In data pipelines, prioritize laws that can be verified independently:

| Stage | Invariant or Property | Key Precondition |
| --- | --- | --- |
| Normalization | `normalize(normalize(x)) = normalize(x)` (*idempotence*) | Normalization has consistent rules, independent of clock/system state |
| Key normalization | Equivalent variants like `"hn"` and `" HN "` yield the same key | Equivalence variants are clearly defined |
| Filtering | `inputCount = keptCount + rejectedCount` | Every record is kept or rejected once, creating no extra records |
| One-to-one mapping | `outputCount = inputCount` | `map` returns one element per input element without error |
| Grouping | Total elements across all groups equals input element count | Each record is assigned one key, with no filtering step |
| Aggregation | Sum across all groups equals input sum | No overflow, rounding/duplication, appropriate addition |
| Deduplication | Each business key appears at most once | Duplication defined by ID/event/state |
| Many-to-one join | Left join preserves order count | Right table has at most one record per key |
| Partitioning | Merging partition results equals whole-dataset processing | Associative merge, no dropped/duplicated elements |
| Rerun / Replay | Published output is not double-counted | Sink/idempotency properly handles replays |

**Do not choose invariants that contradict business logic.** For instance, `flatMap` is allowed to emit 0, 1, or many elements, so pre/post row equality does not apply. Inner joins can reduce row counts; one-to-many joins can increase them. Invariants must mirror the input contract, transformation, and output definition.

## 4. What Should a Generator Produce for Meaningful Tests?

A generator creates data within a defined domain. For orders, generating only region `HN` and amount `100` tests very little.

Data dimensions to combine:

- **Sizes:** empty list, 1 element, a few elements, many elements, near batch-size thresholds.
- **Keys:** repeated keys, multiple keys, skewed key distributions, casing differences, whitespace, `null`, or unrecognized keys.
- **Numeric values:** 0, very small positives, near domain bounds, pairs that could cause overflow, negative values if allowed by contract.
- **Relationships:** records missing join partners, duplicate reference keys, duplicate IDs, out-of-order records.
- **Timestamps:** early events, right on window boundaries, late arrivals, identical timestamps, timezone discrepancies per spec.
- **Statuses/errors:** mixing succeeded and rejected events, retries, interruption after writing partial results.

Use **two separate test kinds**:

1. **Valid inputs:** generator produces only values accepted by the API; checks invariants of successful outputs.
2. **Invalid inputs:** generator deliberately produces out-of-contract data; checks that the system **observably** rejects or quarantines it without silently skewing aggregations.

Constructing valid data **from domain structure** is usually better than generating freeform strings and discarding most of them via assumptions. For example, to test a many-to-one join, generate a customer table with **unique keys directly in the generator**, then generate orders referencing keys from that set.

### Avoid Overusing `assume` to Discard Inputs

A test discarding 99% of generated data via assumption guards executes few useful cases, misses boundaries, and wastes time. Model relationships inside the generator: build the key set first, then generate records referencing those keys. Use `Assume.that(...)` only when a precondition is genuinely awkward to construct directly and the discard rate stays low.

## 5. Java Example with jqwik: Testing Grouping and Aggregation

**jqwik** is a property-based testing library for Java integrating via the **JUnit Platform**. The example below uses Java 11+ syntax to express properties. When setting up a project, add the `net.jqwik:jqwik` dependency at a compatible version and enable JUnit Platform in your test runner (Maven/Gradle/IDE).

The code is a **self-contained test class** at the code level (depending on no external application classes), ready to place under your test directory once jqwik is configured. The illustration uses direct `AssertionError` checks to avoid extra assertion library dependencies.

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.Example;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

class DataProcessingProperties {
    static final class Order {
        final String region;
        final long amountVnd;

        Order(String region, long amountVnd) {
            this.region = region;
            this.amountVnd = amountVnd;
        }
    }

    static String normalizeRegion(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return "UNKNOWN";
        }
        return raw.trim().toUpperCase(Locale.ROOT);
    }

    // Function under test (system under test).
    static Map<String, Long> revenueByRegion(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> normalizeRegion(o.region),
                Collectors.reducing(
                        0L, o -> o.amountVnd, Math::addExact)));
    }

    static Map<String, Long> countByRegion(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> normalizeRegion(o.region),
                Collectors.counting()));
    }

    @Provide
    Arbitrary<String> rawRegions() {
        return Arbitraries.of(
                "HN", " hn ", "HCM", "hcm", " DN ",
                "OTHER", "UNKNOWN", "", "  ");
    }

    @Provide
    Arbitrary<List<Order>> orders() {
        Arbitrary<String> regions = rawRegions();
        // 100 * 1_000_000 < Long.MAX_VALUE: test domain cannot overflow.
        Arbitrary<Long> amounts =
                Arbitraries.longs().between(0L, 1_000_000L);

        Arbitrary<Order> oneOrder = Combinators.combine(regions, amounts)
                .as(Order::new);
        return oneOrder.list().ofMinSize(0).ofMaxSize(100);
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    @Property(tries = 300)
    void normalizationIsIdempotent(@ForAll("rawRegions") String raw) {
        String once = normalizeRegion(raw);
        String twice = normalizeRegion(once);
        require(once.equals(twice), "normalize is not idempotent");
    }

    @Property(tries = 300)
    void groupingPreservesCountAndSum(@ForAll("orders") List<Order> data) {
        Map<String, Long> groupedCounts = countByRegion(data);
        Map<String, Long> groupedRevenue = revenueByRegion(data);

        long actualCount = groupedCounts.values().stream()
                .mapToLong(Long::longValue).sum();
        long expectedRevenue = data.stream()
                .mapToLong(o -> o.amountVnd).sum();
        long actualRevenue = groupedRevenue.values().stream()
                .mapToLong(Long::longValue).sum();

        require(actualCount == data.size(),
                "Grouping dropped or duplicated records");
        require(actualRevenue == expectedRevenue,
                "Grouped sum differs from input sum");
    }

    @Property(tries = 300)
    void groupingMatchesIndependentOracle(
            @ForAll("orders") List<Order> data) {
        // Simple oracle: loop independent of Collectors.groupingBy.
        Map<String, Long> expected = new HashMap<>();
        for (Order order : data) {
            String key = normalizeRegion(order.region);
            expected.merge(key, order.amountVnd, Math::addExact);
        }

        Map<String, Long> actual = revenueByRegion(data);
        require(expected.equals(actual),
                "Grouping result differs from loop oracle");
    }

    @Property(tries = 300)
    void aggregationDoesNotDependOnInputOrder(
            @ForAll("orders") List<Order> data) {
        List<Order> reversed = new ArrayList<>(data);
        Collections.reverse(reversed);

        Map<String, Long> original = revenueByRegion(data);
        Map<String, Long> reordered = revenueByRegion(reversed);
        require(original.equals(reordered),
                "Reordering input changed total amounts");
    }

    @Example
    void handlesEmptyInputAndMissingRegion() {
        require(revenueByRegion(Collections.emptyList()).isEmpty(),
                "Empty input must yield an empty map");

        List<Order> one = Arrays.asList(new Order(null, 100L));
        require(Long.valueOf(100L).equals(
                revenueByRegion(one).get("UNKNOWN")),
                "Null region must normalize to UNKNOWN");
    }

    @Example
    void detectsOverflowInsteadOfReturningWrongSum() {
        List<Order> input = Arrays.asList(
                new Order("HN", Long.MAX_VALUE),
                new Order("HN", 1L));
        try {
            revenueByRegion(input);
            throw new AssertionError("Must detect long overflow");
        } catch (ArithmeticException expected) {
            // Math.addExact prevented total from exceeding long range.
        }
    }
}
```

### Reading Each Part of the Example

- `@Provide` declares **generators** named `rawRegions` and `orders`.
- `Arbitraries.longs().between(0L, 1_000_000L)` generates valid amounts within the chosen domain; `oneOrder.list().ofMinSize(0).ofMaxSize(100)` generates lists of varying sizes, including **empty**.
- `Combinators.combine(...).as(Order::new)` constructs `Order` objects from components; easily extended with payment status, timestamp, or ID.
- `@Property(tries = 300)` instructs the framework to test many inputs from the generator domain. Try count is a configuration parameter, not a guarantee of complete coverage.
- `@Example` retains **critical boundary cases** like `null`, empty sets, and overflow, even when general random generation might not hit them.
- `Math.addExact` ensures `long` addition throws on overflow instead of wrapping silently. Normal monetary generation avoids overflow so success-path invariants have clear preconditions.

In the sample code, the Stream API grouping method is the **subject under test**, while the `for` loop is a **relatively independent oracle**. Replacing `Collectors.groupingBy` with a hand-written grouping using the exact same algorithm on both sides would reduce the oracle's power to detect shared bugs. Independence of check logic matters greatly.

## 6. Do Not Compare Sums Alone: One Invariant Can Miss Many Bugs

Suppose the data is:

```text
HN,100
HCM,200
DN,0
```

If a developer accidentally writes:

```java
List<Order> kept = orders.stream()
        .filter(o -> o.amountVnd > 0)
        .collect(Collectors.toList());
```

Then the **total amount is still 300**, yet record `DN,0` disappeared. The “total sum preserved” property **fails to catch** this bug. The “record count preserved” property will catch it.

Conversely, if the code fails to normalize keys and puts `"HN"` and `" hn "` into separate groups, **total amount and row count can still be right**. In that case, you need key-normalization invariants and an oracle comparing **per-group values**.

| Hidden Bug | Sum Conservation | Count Conservation | Per-Key / Oracle Check |
| --- | --- | --- | --- |
| Drops a zero-amount record | May still pass | Fails | May fail |
| Misassigns region while keeping amount | Passes | Passes | Fails |
| Duplicates a positive-amount record | Fails | Fails | Fails |
| Duplicates and drops records whose amounts cancel out | May pass | May pass | May fail |

Designing multiple properties **sensitive to different error types** is much more effective than writing several tests checking the same sum.

## 7. Metamorphic Testing: Checking Relationships Under Input Transformations

When full outputs for random datasets cannot be known ahead of time, check **relationships between two runs**. This is *metamorphic testing*.

### 7.1. Permuting Data Does Not Alter Aggregation Results

With non-overflowing integer addition, reordering records must not change **`Map<region, sum>`**. The `aggregationDoesNotDependOnInputOrder` property in Section 5 used list reversal as its transformation.

You can also shuffle lists using `Collections.shuffle(copy, new Random(seed))`. Never compare `Map.toString()` because `HashMap` key display order is not guaranteed.

### 7.2. Doubling Amounts Doubles Every Group Total

When all `amountVnd` are non-negative and do not overflow in either run:

\[
\operatorname{groupSum}(2 \times R)
=2 \times \operatorname{groupSum}(R)
\]

An additional property placed in Section 5's example class:

```java
@Property(tries = 200)
void doublingAmountsDoublesEveryGroup(
        @ForAll("orders") List<Order> data) {
    List<Order> doubled = data.stream()
            .map(o -> new Order(
                    o.region, Math.multiplyExact(o.amountVnd, 2L)))
            .collect(Collectors.toList());

    Map<String, Long> original = revenueByRegion(data);
    Map<String, Long> updated = revenueByRegion(doubled);
    require(original.keySet().equals(updated.keySet()),
            "Changing amount must not change group keys");
    for (String region : original.keySet()) {
        long expected = Math.multiplyExact(original.get(region), 2L);
        require(updated.get(region) == expected,
                "Group sum did not double");
    }
}
```

The `Long == long` comparison in the example **unboxes to compare numeric values**, not object identity. The current generation range guarantees no overflow upon doubling. If extending amounts close to `Long.MAX_VALUE`, update preconditions or separately test overflow rejection behavior.

### 7.3. Partitioning and Merging Must Match Whole-Dataset Execution

For an order set partitioned into two parts `A` and `B` where every order appears exactly once:

\[
\operatorname{aggregate}(A \uplus B)
=\operatorname{merge}(
\operatorname{aggregate}(A),
\operatorname{aggregate}(B))
\]

The `\uplus` symbol denotes multiset union **preserving multiplicities**. This law is crucial when moving from sequential Java Streams to `parallelStream()` or a distributed engine where data is partitioned.

```java
// Placed inside DataProcessingProperties from Section 5.
@Property(tries = 300)
void partitionAndMergeMatchesWhole(
        @ForAll("orders") List<Order> data) {
    int splitAt = data.size() / 2;
    List<Order> left = data.subList(0, splitAt);
    List<Order> right = data.subList(splitAt, data.size());

    Map<String, Long> merged = new HashMap<>(revenueByRegion(left));
    revenueByRegion(right).forEach(
            (key, value) -> merged.merge(key, value, Math::addExact));

    require(merged.equals(revenueByRegion(data)),
            "Partition merge differs from whole aggregation");
}
```

**Mandatory conditions:** merging must align with partitioning without dropping or duplicating inputs. Floating-point `double` addition can show rounding differences when summation order changes; exact `==` comparisons cannot be assumed if arithmetic tolerance is allowed. Order-dependent operations, like `first()` or time-ordered string concatenation, also do not satisfy this law unless ordering and associativity rules are preserved.

## 8. Testing Filtering, Grouping, Joining, and Record Conservation

### 8.1. Filtering: Splitting Input into Kept and Rejected

If the classification rule is pure and every record is assigned **exactly one** status:

```java
// Assume records is List<Order>, validOrder is Predicate<Order>.
Map<Boolean, List<Order>> partitions = records.stream()
        .collect(Collectors.partitioningBy(validOrder));

long kept = partitions.get(true).size();
long rejected = partitions.get(false).size();
if (kept + rejected != records.size()) {
    throw new AssertionError("Classification dropped records");
}
```

`partitioningBy` always returns both `true`/`false` buckets, even if one is empty. In a real pipeline, also track records that **failed to parse** before constructing `Order`; if a parser skips malformed lines, invariants at the `List<Order>` level will miss lost source rows.

A follow-on rule is:

\[
\operatorname{inputCount}
=\operatorname{acceptedCount}
+\operatorname{rejectedCount}
\]

and, if every accepted record belongs to exactly one group:

\[
\operatorname{acceptedCount}
=\sum_k \operatorname{countByGroup}(k)
\]

Monetary totals **after filtering** must be checked against the **accepted set**, not automatically equated to the total across all raw inputs.

### 8.2. Joins: Correct Row Counts Depend on Cardinality

Given `orders` and `customers`:

| Relationship | Checkable Invariant |
| --- | --- |
| **Many-to-one left join**, unique `customerId` in customer table | Output row count equals `orders` row count |
| **Many-to-one inner join** | Output row count equals matched `orders` count; never exceeds `orders` |
| **One-to-many left join** | Output row count can exceed `orders`; many-to-one count invariant does not apply |
| **Join with possible unmatched keys** | `matched + unmatched = input` under explicit classification rules |

For example, a generator test for a many-to-one join should:

1. Generate a set of unique `customerId`s.
2. Generate orders, some referencing existing customers and some referencing nonexistent IDs.
3. Run the left join; verify order counts are preserved, unmatched counts match, and order amounts are not multiplied.
4. Mutate the generator to intentionally produce duplicate customer keys; verify the system **rejects corrupt reference data** or applies a defined selection rule.

If a customer legitimately has multiple historical versions over time, define the version-selection logic (effective time/SCD) before writing invariants. Do not enforce “keys are always unique” when the data model intentionally tracks history.

### 8.3. Deduplication: Distinguishing Duplicates from Valid Updates

The property “each `orderId` has at most one row” suits a **current-state** table when the contract defines key-based upserts. However, an **append-only** event stream can hold multiple valid updates for the same order, such as `Created`, `Paid`, and `Cancelled`. Deduplicating by `orderId` there would lose information. Generators must faithfully simulate event versions, event IDs, and business rules.

## 9. Shrinking: From Long Inputs to Understandable Counterexamples

When a property fails, the framework attempts to **shrink the input** within the bounds allowed by the generator. For an order list, the shrinker may drop elements, reduce numeric values, or pick simpler keys.

Suppose buggy code drops records with `amountVnd == 0`, while only checking row-count conservation. An ideal counterexample is:

```text
Input:  [Order(region="HN", amountVnd=0)]
Actual: [] 
Expected count: 1
Actual count: 0
```

This case is far easier to understand than a 100-order list mixing multiple statuses. Still, shrinking **does not guarantee finding the absolute smallest counterexample**; results depend on the generator and how failure conditions are formulated.

To make a failing run reproducible:

- Record the **seed** and counterexample reported by the framework, along with generator version, source commit, JDK, and test library versions when needed.
- Re-run with the **same seed and configuration** as supported by the framework; note that changing generator versions can alter the generated sequence.
- After fixing the bug, add a fixed `@Example` for the minimal counterexample alongside the property for clear regression protection.
- Avoid generators reading `Instant.now()`, `Math.random()`, or uncontrolled external services; they hurt reproducibility.
- If properties involve concurrency, do not assume a seed controls **thread scheduling**. Race bugs may require stress tests and dedicated schedule control.

**Do not rewrite properties just to make them green.** If a test uncovers a counterexample inside the valid business domain, inspect the contract and fix the implementation. Narrow generator domains only when an actual business-confirmed precondition exists; never exclude tricky data merely because it breaks a test.

## 10. Testing Parallel and Distributed Execution

### Java `parallelStream()`

`map`, `filter`, and `groupingBy` classifiers should be pure, without mutating unsynchronized shared variables. You can write a property comparing sequential and parallel outputs:

```java
@Property(tries = 300)
void parallelMatchesSequential(@ForAll("orders") List<Order> data) {
    Map<String, Long> sequential = revenueByRegion(data);
    Map<String, Long> parallel = data.parallelStream().collect(
            Collectors.groupingBy(
                    o -> normalizeRegion(o.region),
                    Collectors.reducing(
                            0L, o -> o.amountVnd, Math::addExact)));

    require(sequential.equals(parallel),
            "Parallel aggregation differs from sequential");
}
```

With non-overflowing `long`s, addition is associative and commutative, so both approaches produce equal results. With `double`, different summation orders can create rounding differences; when business permits, use an explicitly justified error tolerance instead of exact equality. `Map.equals` checks key-value mappings regardless of print order.

A passing property does not suffice to rule out **race conditions**, deadlocks, or resource leaks; supplement with concurrency and load tests whenever pipelines use shared state, I/O, or executors.

### Distributed Engines

With Spark or other distributed engines, generate a small dataset and then:

1. Run a **sequential oracle** on the JVM.
2. Load that exact set across multiple partitions, varying partition counts and key skew.
3. Run the distributed processing and collect a **small enough output** to compare by key.
4. Test empty inputs, hot keys, duplicates, and single task/partition failures.
5. Verify retries or reruns do not duplicate published output when the contract requires idempotency.

For large outputs, never `collect()` everything to the driver just to compare. Reconcile per-partition metrics, appropriate checksums, or targeted samples; understand the limits of approximate checks.

## 11. Streaming: Invariants Dependent on Windows, State, and Observation Time

In streaming, the exact same set of events can produce different intermediate outputs depending on **arrival order**, **event time**, **watermarks**, **grace periods**, and **state recovery points**. Therefore, state explicitly *when* an invariant is checked.

For example, computing revenue in 5-minute tumbling windows:

- An event at 10:01 belongs to window `[10:00, 10:05)`; an event right at 10:05 belongs to the next window `[10:05, 10:10)`.
- An event with event time 10:02 arriving at 10:07 may still be accepted or deemed too late depending on watermark/grace and the processing contract.
- Total revenue at 10:04 is only an **interim total** while the window is open; do not compare it against the final batch total of all future events.

Properties worth checking:

| Property | Precondition / Scope |
| --- | --- |
| Each event belongs to one tumbling window | Uses half-open `[start, end)` rule and valid event time |
| Window sum equals batch oracle | Counts only accepted events per late-event policy, once window has closed |
| Changing arrival order leaves final sum unchanged | Same events within accepted bounds; associative aggregator |
| Recovery after failure does not double sums | State, offsets, checkpoints, and output writes meet required guarantees |
| Error/late record counts are tracked | System exposes a clear channel or metric for rejected records |

For stream joins, generators should produce **two event streams** with matching or mismatched keys and timestamps near window boundaries, then simulate multiple arrival orders. Never assume “every key-matching pair will join” when an engine applies time bounds or expires old state.

Properties describe **business logic**; end-to-end tests must also verify **timeouts, backpressure, retries, duplicates, and retention**. An engine offering checkpoints does not automatically guarantee exactly-once writes to an external system.

## 12. Common Mistakes When Writing Property-Based Tests

| Mistake | Why It Is Dangerous | How to Fix |
| --- | --- | --- |
| Generator only produces “clean” values | Never touches empty, null, duplicate keys, boundaries | Deliberately generate equivalence classes and boundary values |
| Test copies production algorithm verbatim | Same bug can appear in both test and implementation | Use simple/independent oracles or metamorphic relations |
| Invariant lacks preconditions | False failures from valid filtering, joins, overflows, or rounding | Document domain and output contract explicitly |
| Checking only totals, skipping counts and per-group values | Can miss zero-amount drops or key misassignments | Combine count, sum, key set, and oracle |
| Using exact `==` on `double` | Summation order changes rounding | Choose an exact monetary model or proper tolerance |
| Relying on `HashMap` ordering | Print order can vary | Compare with `Map.equals` or sort for display |
| Overusing `assume` and discarding many inputs | Few valid cases execute | Construct valid data directly by structure |
| Discarding seeds and counterexamples after failures | Hard to reproduce and guard against regressions | Log seed, save regression example |
| Generating time/system-dependent data | Flaky across machines and runs | Fix `Clock`, `ZoneId`, `Locale`, and reference data |
| Concluding no races because property output matches | Races can be rare and schedule-dependent | Add concurrency, stress, and fault-injection tests |
| Using tiny-dataset tests as performance proof | Correctness and throughput are distinct properties | Separate benchmarking, profile on representative data |

## 13. Process for Applying to the DATA_PROCESSING Module

When developing a new pipeline, proceed in order:

1. **Write each step's contract:** input/output counts, required fields, keys, filter rules, join cardinality, aggregations, and bad-data policies.
2. **Select valuable invariants:** count/sum conservation where applicable, normalization idempotence, permutation invariance, partition-vs-whole equivalence, per-key accuracy.
3. **Design domain-reflective generators:** sizes, key distribution, nulls/missing, duplicates, late data, boundary timestamps, large numbers, and missing join partners.
4. **Use a simple oracle:** sequential loop or independent calculation on small sets; combine with metamorphic properties when full results cannot be known upfront.
5. **Let the framework generate and shrink:** inspect counterexamples with their seeds; determine whether the bug is in the spec, pipeline, or generator.
6. **Save regression tests:** after fixing, record the minimal failing case for fast checks even if random try counts change.
7. **Scale execution:** compare sequential vs. parallel, partitioned, and windowed runs; verify fault/retry/idempotency resilience in integration.
8. **Monitor real quality:** feed count, sum, rejected, unmatched, duplicate, and lineage metrics into monitoring to spot drift after deployment.

An invariant should answer one concrete question: **“What must always be true, on what data domain, at which stage, and at what observation point?”** Answering those four parts clearly enables property-based testing to uncover subtle pipeline bugs far beyond a handful of fixed examples, while establishing a reliable verification baseline for batch, streaming, and distributed processing.

# Testing Partition-and-Merge Equivalence (Split–Merge Invariance)

## 1. Why Must Split–Merge Invariance Be Tested?

In the **Testing** chapter of the **DATA_PROCESSING** module, data pipelines typically read, normalize, filter, transform, join, group, and aggregate using Java Collections and the Stream API. As volume grows, inputs can be split into multiple parts (*chunks*, *partitions*, *shards*), processed independently, and merged back together. This pattern also appears in `parallelStream()`, batch processing, keyed streaming, and distributed computing.

A split–merge optimization is valid only when **the business output remains equivalent to processing the entire input at once**, given identical data, rule versions, and comparison checkpoints. For example:

```text
Input: [FOOD 10.00, BOOKS 3.25, FOOD 2.50, FOOD 4.00, BOOKS 1.25]

Direct processing:
  FOOD  -> 16.50
  BOOKS ->  4.50

Split into two parts:
  P1: [FOOD 10.00, BOOKS 3.25, FOOD 2.50]
  P2: [FOOD 4.00, BOOKS 1.25]

Per-part totals:
  P1: FOOD=12.50, BOOKS=3.25
  P2: FOOD= 4.00, BOOKS=1.25

After merging:
  FOOD=16.50, BOOKS=4.50
```

Passing on the example above is not enough to prove an algorithm always works. You must test varying partition counts, empty partitions, keys spanning multiple partitions, filter rules, merge orders, retries, arithmetic rounding, and aggregations that cannot simply be combined from local outputs.

This lesson guides building an independent **oracle**, mergeable state models, checking mathematical conditions, writing runnable Java 17 examples, and extending tests to batch, streaming, and distributed systems.

## 2. Correctness Contract for Splitting and Merging

Let `X` be the input collection (preserving multiplicities of each record), `F(X)` the result of direct processing, and `P1, ..., Pk` the parts split from `X`. Let `A(Pi)` be the **aggregated state** of part `Pi`; `merge` combines states, and `finish` produces the final result.

The property to test:

```text
F(X) == finish(merge(A(P1), A(P2), ..., A(Pk)))
```

This equation is meaningful when the split preserves inputs:

- Every record in scope appears the exact prescribed number of times—neither lost at partition boundaries nor duplicated.
- All parts share the same normalization, schema, rule version, reference snapshots, and business parameters.
- Outputs are compared **semantically**: `Map` by key set, ordered list, or multiset per contract, and monetary values under precision/scale rules.
- States are compared only at **corresponding completion points**: same batch, checkpoint, closed window, or consistent snapshot.

For accumulators merged in a tree, also check:

```text
merge(merge(a, b), c) == merge(a, merge(b, c))  // associativity
merge(identity, a) == a == merge(a, identity)  // identity element
```

If the scheduler can alter **merge order**, we must also have `merge(a, b) == merge(b, a)` (commutativity), or fix an allowed merge order. String concatenation, for example, is associative but not commutative: `"ab"` differs from `"ba"`.

```mermaid
flowchart TD
    X["X: input dataset"] --> B["F(X): direct processing"]
    X --> P["Split P1, P2, ..., Pk"]
    P --> A["Compute A(Pi) per part"]
    A --> M["merge states"]
    M --> R["finish → partitioned output"]
    B --> C{"Compare per contract"}
    R --> C
    C -->|"Equal"| OK["PASS"]
    C -->|"Different"| F["FAIL: investigate partition/merge"]
```

**Split–merge invariance differs from performance testing.** An algorithm can be fast yet wrong; it can be right yet slower due to splitting and coordination overhead. Prove correctness first, then benchmark.

## 3. Choosing Mergeable Intermediate State

| Business Metric | Local State | Correct Merge Operation | Common Mistake |
| --- | --- | --- | --- |
| Count | `count` | Add counts | Double-counting records on retry |
| Sum | `sum` | Add sums | Overflow, rounding before merging |
| Grouped sum | `Map<K, sum>` | Merge per key | Different key normalization across parts |
| Average | `(sum, count)` | Sum both, divide once at the end | Averaging averages |
| Min/max | Optional value or `hasValue` flag | Pick min/max; handle empty parts | Wrong default `0` for negative data |
| Exact distinct | `Set<K>` | Set union, take `size` | Adding local distinct counts |
| Histogram | `Map<bucket, count>` | Sum per bucket | Inconsistent bucket boundaries |
| Top-K | Minimal candidate set required | Merge candidates, re-select K with same comparator | Losing results at ties |
| Variance | `n`, mean, and `M2` state | Appropriate combined variance formula | Adding per-part variances |
| Ordered sequence | List with order metadata | Concatenate in original order | Unordered merging |

Example with averages: `P1=[1,2]` (average 1.5) and `P2=[100]` (average 100). The average of the two averages is **50.75**, whereas the true overall average is `103/3 = 34.333...`. The state to merge is `sum=103, count=3`, dividing only at the end.

Similarly, if `P1=["A","B"]` and `P2=["B","C"]`, adding local distinct counts yields `2+2=4`, which disagrees with the global distinct count of 3. You must union key sets or use a compatible sketch for estimation when exactness is infeasible.

With `double`, associativity may not hold bit-for-bit due to floating-point rounding even when addition is mathematically associative. For money, prefer exact numeric types like `BigDecimal` or integer minor units; if using floats, define business tolerance prior to testing.

## 4. Building an Independent Oracle and Comparison Strategy

A good test does not simply invoke the exact same helper twice. If both the baseline and the partitioned version share a buggy helper, their outputs will still match.

Use three confirmation layers:

1. **Known fixture results:** a small fixture with manually calculated answers including duplicate keys, invalid records, and varied numbers.
2. **Sequential baseline:** a readable, structurally independent implementation (e.g., a `for` loop) running on the entire dataset.
3. **Split–merge version:** local aggregation via the Stream API or workers, merged according to contract.

When comparing outputs, `HashMap.equals` works if value types have proper `equals` semantics. However, `BigDecimal("1.0").equals(BigDecimal("1.00"))` returns `false` even though they are numerically equal under `compareTo`. Therefore, comparison rules must specify explicitly: compare **numeric value** or also representation/scale.

For list outputs **where order is irrelevant**, `Set` is not a complete oracle: it erases multiplicities. Compare a **multiset** via a frequency `Map<Value, Long>`, or normalize and compare sorted lists using a valid comparator. When order matters, verify encounter order, not just the set of values.

## 5. Complete Java 17 Example

Requirement: given sales transactions, filter `amount > 0`, normalize category, compute transaction counts and total amounts per category. Local state `Stats(count, sum)` provides a safe `merge` function and `average` computed **only after merging**.

The program runs standalone on Java 17+ without JUnit. Checks throw `AssertionError` on mismatch even without JVM flag `-ea`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.stream.Collectors;

public class PartitionMergePropertyDemo {
    record Sale(String eventId, String category, BigDecimal amount) {}

    record Stats(long count, BigDecimal sum) {
        static Stats empty() {
            return new Stats(0L, BigDecimal.ZERO);
        }

        Stats merge(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }

        BigDecimal average(int scale) {
            if (count == 0) {
                throw new IllegalStateException("Empty group");
            }
            return sum.divide(
                BigDecimal.valueOf(count), scale, RoundingMode.HALF_UP
            );
        }
    }

    static String key(Sale sale) {
        return sale.category().strip().toUpperCase(Locale.ROOT);
    }

    static boolean accepted(Sale sale) {
        return sale.amount().signum() > 0;
    }

    // Baseline: two sequential Maps, independent of the shard reducer.
    static Map<String, Stats> baseline(List<Sale> input) {
        Map<String, Long> counts = new HashMap<>();
        Map<String, BigDecimal> sums = new HashMap<>();
        for (Sale sale : input) {
            if (!accepted(sale)) continue;
            String group = key(sale);
            counts.merge(group, 1L, Math::addExact);
            sums.merge(group, sale.amount(), BigDecimal::add);
        }

        Map<String, Stats> result = new HashMap<>();
        counts.forEach((group, count) ->
            result.put(group, new Stats(count, sums.get(group))));
        return result;
    }

    // Mergeable local output without touching shared state.
    static Map<String, Stats> aggregatePart(List<Sale> part) {
        return part.stream()
            .filter(PartitionMergePropertyDemo::accepted)
            .collect(Collectors.toMap(
                PartitionMergePropertyDemo::key,
                sale -> new Stats(1L, sale.amount()),
                Stats::merge
            ));
    }

    static Map<String, Stats> mergeAll(
            List<Map<String, Stats>> partials) {
        Map<String, Stats> result = new HashMap<>();
        for (Map<String, Stats> partial : partials) {
            partial.forEach((group, stats) ->
                result.merge(group, stats, Stats::merge));
        }
        return result;
    }

    // Contiguous or round-robin split. Allows shard count > row count.
    static List<List<Sale>> split(
            List<Sale> input, int k, boolean roundRobin) {
        if (k <= 0) throw new IllegalArgumentException("Invalid k");

        List<List<Sale>> parts = new ArrayList<>();
        for (int p = 0; p < k; p++) {
            parts.add(new ArrayList<>());
        }
        for (int i = 0; i < input.size(); i++) {
            int partition = roundRobin
                ? i % k
                : (int) ((long) i * k / input.size());
            parts.get(partition).add(input.get(i));
        }
        return parts;
    }

    // Each eventId appears the exact number of times present in input.
    static void checkInputMultiset(
            List<Sale> input, List<List<Sale>> parts) {
        Map<String, Long> expected = new HashMap<>();
        Map<String, Long> actual = new HashMap<>();
        for (Sale sale : input) {
            expected.merge(sale.eventId(), 1L, Long::sum);
        }
        for (List<Sale> part : parts) {
            for (Sale sale : part) {
                actual.merge(sale.eventId(), 1L, Long::sum);
            }
        }
        if (!expected.equals(actual)) {
            throw new AssertionError("Input lost/duplicated: " + actual);
        }
    }

    // Compare numerically and by key set, independent of HashMap order.
    static void checkEquivalent(
            Map<String, Stats> expected,
            Map<String, Stats> actual,
            String scenario) {
        if (!expected.keySet().equals(actual.keySet())) {
            throw new AssertionError(scenario + ": keys differ");
        }
        for (String key : expected.keySet()) {
            Stats x = expected.get(key);
            Stats y = actual.get(key);
            if (x.count() != y.count()
                    || x.sum().compareTo(y.sum()) != 0) {
                throw new AssertionError(
                    scenario + ": " + key + " expected="
                    + x + ", actual=" + y);
            }
        }
    }

    static List<Sale> fixture() {
        return List.of(
            new Sale("s/1", " food ", new BigDecimal("10.00")),
            new Sale("s/2", "books", new BigDecimal("3.25")),
            new Sale("s/3", "FOOD", new BigDecimal("2.50")),
            new Sale("s/4", "books", new BigDecimal("-1.00")),
            new Sale("s/5", "food", new BigDecimal("0.00")),
            new Sale("s/6", "TECH", new BigDecimal("100.00")),
            new Sale("s/7", "books", new BigDecimal("1.25")),
            new Sale("s/8", "food", new BigDecimal("4.00")),
            new Sale("s/9", "tech", new BigDecimal("2.00"))
        );
    }

    static void testDataset(List<Sale> input) {
        Map<String, Stats> expected = baseline(input);
        for (int k : new int[] {1, 2, 3, 5, 11}) {
            for (boolean roundRobin : new boolean[] {false, true}) {
                List<List<Sale>> parts = split(input, k, roundRobin);
                checkInputMultiset(input, parts);

                List<Map<String, Stats>> partials = new ArrayList<>();
                for (List<Sale> part : parts) {
                    partials.add(aggregatePart(part));
                }

                String scenario = "k=" + k
                    + ", roundRobin=" + roundRobin;
                checkEquivalent(expected, mergeAll(partials), scenario);

                Collections.shuffle(
                    partials, new Random(20261129L + k
                        + (roundRobin ? 100L : 0L)));
                checkEquivalent(
                    expected, mergeAll(partials), scenario + "/shuffle");
            }
        }
    }

    public static void main(String[] args) {
        List<Sale> sample = fixture();
        Map<String, Stats> answer = baseline(sample);

        // Fixed oracle calculated independently from fixture.
        checkEquivalent(Map.of(
            "FOOD", new Stats(3, new BigDecimal("16.50")),
            "BOOKS", new Stats(2, new BigDecimal("4.50")),
            "TECH", new Stats(2, new BigDecimal("102.00"))
        ), answer, "known fixture");

        testDataset(sample);
        testDataset(List.of());              // Empty set.
        testDataset(sample.subList(0, 1));   // Single element.

        List<Sale> generated = new ArrayList<>();
        String[] categories = {"FOOD", "books", "TECH", "Food"};
        for (int i = 0; i < 200; i++) {
            String amount = (i % 13 == 0 ? "-" : "")
                + (i % 97) + ".00";
            generated.add(new Sale(
                "gen/" + i, categories[i % categories.length],
                new BigDecimal(amount)));
        }
        testDataset(generated);
        Collections.reverse(generated);
        testDataset(generated);

        System.out.println(
            "PASS: baseline == split/merge on all scenarios");
        System.out.println(
            "FOOD average = " + answer.get("FOOD").average(2));
    }
}
```

Expected output:

```text
PASS: baseline == split/merge on all scenarios
FOOD average = 5.50
```

Explanation:

- `Stats.merge` adds `count` and `sum`. `Stats.empty()` is the identity element and creates no extra groups when merging empty shards.
- `baseline` uses a sequential loop and two Maps; `aggregatePart` uses `Stream.filter` and `Collectors.toMap` with an explicit merge function.
- `checkInputMultiset` verifies splitting preserves multiplicities by `eventId`. In the fixture, IDs are unique per source record. When real redelivery duplicates exist, a dedup contract is required prior to this check.
- `checkEquivalent` is independent of Map order and checks both counts and numeric sums.
- `testDataset` tests 5 shard counts, two splitting strategies, normal merges, and merge order shuffled via reproducible seeds. Empty sets, single records, and 200 records are also tested.
- `Math.addExact` surfaces `long` overflow instead of letting counts silently wrap negative.
- `average` is computed only on output after merging all sums/counts. Rounding local averages first and then averaging across shards does not preserve results.

The example tests **in-memory logic**; it does not prove thread safety of concurrent execution, does not measure throughput, and does not simulate DB/broker crashes or checkpoint recovery.

## 6. Bugs to Trigger Deliberately

### 6.1. Drops or Double-Counting at Boundaries

If a shard is omitted during merge, output loses revenue. If a record accidentally lands in two shards, output inflates. Tests must verify **input multiplicities** even before aggregation; comparing final results alone can mask errors if two discrepancies accidentally cancel out.

If two transactions share the same amount but have different `eventId`s, both must be counted. Converting `List` into `Set<BigDecimal>` drops one transaction. Conversely, records sharing an `eventId` due to broker redelivery need cross-shard idempotency/dedup rules.

### 6.2. Faulty Associativity or Ordering

Subtraction is non-associative: `(10 - 3) - 2 = 5`, while `10 - (3 - 2) = 9`. Using subtraction in tree-based reductions changes output depending on how data is split. String concatenation is associative but non-commutative; if business expects `A-B-C`, you must not shuffle merge order.

`double` addition can differ due to rounding when addition order changes. Enforce business tolerance limits, and distinguish exact equality from approximate equality.

### 6.3. Inconsistent Key Normalization

`" food "`, `"FOOD"`, and `"food"` fold into `FOOD` when using `strip().toUpperCase(Locale.ROOT)`. If shards use different locales, null rules, or normalization versions, outputs split into multiple groups. Tests should include mixed case, whitespace, Unicode, and missing keys.

### 6.4. Misusing Side Effects in Parallel Streams

Never share a `HashMap` or increment a `long` variable inside `parallelStream().forEach(...)` without proper synchronization. Passing occasionally does not prove safety. Prefer collectors with proper merge contracts or worker-local state merged at clear boundaries.

## 7. Property Testing Instead of Only a Few Examples

Shard count, split strategy, and merge order can be treated as transformations that **must not change outputs** for commutative aggregations:

| Test Transformation | Property |
| --- | --- |
| Single shard holding all records | Matches baseline result |
| `k` larger than record count | Empty partitions do not change results |
| Round-robin instead of contiguous split | Result unchanged |
| Moving one record to another shard, preserving multiplicity | Result unchanged |
| Adding an empty shard | `merge(identity, a) = a` |
| Changing merge order | Result unchanged if merge is commutative |
| Records sharing a key appear in multiple shards | Per-key sums remain accurate |
| Permuting input | Result unchanged if business is order-independent |
| Adding a record validly filtered out by policy | Sums of accepted records stay unchanged |

*Property-based testing* can generate hundreds of datasets/partitionings from deterministic seeds and save failing seeds. On mismatch, shrink data and shard count to locate minimal counterexamples. External libraries are not strictly required for this style; Section 5's program demonstrates a lightweight form of *metamorphic testing*.

Even with many seeds, keep at least one **hand-calculated oracle** to catch cases where both the baseline and split–merge implementations share the same bug.

## 8. When Partitioning Changes the Meaning of Processing

### 8.1. Joins

For `orders JOIN customers ON customerId`, if orders are partitioned by `orderId` while customers are partitioned by `customerId`, matching rows can live on different shards. **Joining locally inside each shard and concatenating outputs** drops those matches.

Design data distribution properly: repartition both sides on the join key, broadcast small reference tables if suitable, or use the engine's shuffle mechanism. Tests should place a matching `order` and `customer` into different initial shards, then verify `inner join`, `left join`, nulls, and 1–n multiplicities all match the baseline.

### 8.2. Grouping and Top-K

After `groupingBy(customerId)`, output row counts are usually smaller than input row counts. Never treat lower output counts as data loss; reconcile accepted counts and trace input-to-group lineage.

For top-K, computing local top-K and merging works when each part keeps **enough candidates** and uses the exact same comparator/tie-breaker, whereas arbitrary local pagination or limits easily drop items near boundaries. Test right around the K-th position and with tied scores.

### 8.3. Streaming Windows

5-minute windows typically require both `groupKey` and `windowId` in the state key. Events at `10:04:59` and `10:05:00` fall into different windows under `[start, end)`. If shards resolve timezones, watermarks, or time rules differently, merged outputs break.

When comparing streaming results, freeze **the same offset set and watermark/checkpoint mark**, comparing closed windows or accounting for updates/retractions per late-event policy. Never expect snapshots of two unbounded streams taken at different times to match.

### 8.4. Order- and State-Dependent Transformations

Rules like “three consecutive failures,” “balance after each transaction,” or “most recent record” do not preserve results under arbitrary partitioning. Preserve per-key ordering, design mergeable state holding sufficient context (when feasible), and test tie-breakers. Without a valid merge contract, restrict partitioning rather than assuming every stage parallelizes safely.

## 9. Integration Testing: Retries, Faults, and Distributed Processing

In-memory properties form the foundation, yet pipelines with I/O and distributed workers face additional failures:

| Testing Layer | Scenario | How to Verify |
| --- | --- | --- |
| Unit/property | Varying shard counts, merge orders, empty data | Matches oracle and input multiset |
| Concurrent | Multiple workers merging simultaneously | No lost updates / race conditions |
| Integration | Reading files, DB, message brokers, writing sinks | Reconcile record counts, manifests, write confirmations |
| Fault injection | Crash after writing but before ack | Retries produce no duplicate output |
| Streaming | Checkpoints, watermarks, late events | Same results on frozen input set |
| Distributed | Rebalance, worker replacement, task replay | Logical outputs remain unchanged |
| Performance | Small/large shards, skew, hot keys | Measure throughput, CPU, memory, and latency |

**At-least-once** delivery can cause an input to be processed multiple times. Summing local `count`s without tracking logical keys and idempotency double-counts redelivered records. Tests must distinguish `attemptCount` from `uniqueProcessedCount`, inspect sink-confirmed outputs, and test recovery after worker failures.

In pipelines with fan-out, joins, or grouping, output row count does not always equal input row count. Reconcile compatible units—input read, excluded, quarantined, accepted, expected output, and published output—alongside lineage explaining 1–n or n–1 relationships.

## 10. Practice Exercises

**Exercise A — Multiple splitting strategies:** Modify the Java 17 program to generate at least 100 random partitions using a reproducible seed; verify every split preserves the input multiset and matches baseline revenue per category.

**Exercise B — Wrong merge function:** Change `Stats(sum, count)` to a single `average` field. Use `[1,2]` and `[100]` to demonstrate the discrepancy; then restore `sum/count` state and round only once at final output.

**Exercise C — Distinct across shards:** Create customer data duplicated across multiple shards; prove that adding local distinct counts fails, then test set union yielding the right answer.

**Exercise D — Joins and windows:** Construct an `order/customer` pair initially in different shards sharing a join key, plus two events straddling a window boundary. Redesign partitioning/state keys so outputs match the baseline.

**Exercise E — Retries:** Simulate a worker writing output without acking and then reprocessing the same `eventId`. Verify idempotency prevents duplicate publishing while attempt metrics still reflect the retry.

Testing succeeds when it proves **inputs are neither dropped nor duplicated**, merged state preserves semantics, results match the oracle across diverse splits, and edge cases are handled. These are the prerequisites for scaling DATA_PROCESSING from sequential Java Streams to parallel, streaming, or distributed execution without altering business outcomes.

# Local Aggregation Before Global Merging

> **Chapter:** Distributed Processing  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

An e-commerce platform receives 100 million transactions per day across multiple partitions. The goal is computing **transaction count and revenue by `(region, currency, 5-minute window)`**. If every worker ships all normalized transactions to a key-aggregating worker, the network must carry nearly the entire dataset through **shuffle**. Yet many transactions sharing the same region and window already sit together on a source worker: they can be summed **before transmission**, sending only compact summaries per local key.

This is **local aggregation before global merging** (*local/partial aggregation before global aggregation*), commonly called *pre-aggregation* or a *combiner* in distributed data processing. A sound combine step cuts network record counts, object allocations, and global-stage work. However, "collapsing data early" **does not automatically preserve correctness**: averages, duplicate IDs, late arrivals, revision updates, multiplying joins, top-K, and order-dependent operations all impose specific conditions.

**Core principle:** replace raw records with a **sufficient partial state** only when a merge operator yields the exact same business outcome as processing every record once at the same logical boundary. With retries, mathematical correctness alone is insufficient: you must also ensure each contribution is counted **once per contract** or compensated properly.

## 1. Learning Outcomes

After this lesson, learners can:

1. Describe the flow **map/normalize → local aggregate → shuffle by key → global merge → finalize → sink**, identifying where network volume shrinks.
2. Distinguish **record count `N`**, **global key count `K`**, **per-worker local key count `Kᵢ`**, **transmitted partials `M`**, and **worker count `P`**.
3. Design accumulators supporting `add(record)`, `merge(partial)`, and `finish()`, explaining associativity, identity elements, and the role of commutativity.
4. Correctly merge `count`, `sum`, `min/max`, and **count-weighted averages**; recognize operations that cannot merge via a simple scalar.
5. Write Java 17 examples using `record`, `HashMap.merge`, `BigDecimal`, `Map.copyOf`, and Stream API to compare direct vs. two-stage local/global aggregation.
6. Estimate benefits and overhead when `Kᵢ ≪ Nᵢ`, under high cardinality, with *hot keys*, across many partitions, and with large partial states.
7. Position pre-aggregation properly relative to validation, dedup, filtering, join/enrichment, windows, and corrections.
8. Design checkpoints, idempotency, fencing, watermarks, TTL, and tests to prevent double-counting partials on worker restarts or result updates.
9. Measure effectiveness via shuffle bytes, partial reduction ratio, peak state, CPU, checkpoints, latency, and **result invariants**.

## 2. From Millions of Events to a Few Keyed Summaries

Suppose worker 0 receives:

```text
eventId   region   amount
e01       HCM      100.00
e02       HN        30.00
e03       HCM       50.00
e04       HCM       25.00
```

Instead of sending four rows to the merge stage, worker 0 can emit:

```text
key=HCM, count=3, sum=175.00, min=25.00, max=100.00
key=HN,  count=1, sum=30.00,  min=30.00, max=30.00
```

Worker 1 may receive other transactions and emit partials for those very keys:

```text
key=HCM, count=2, sum=80.00, min=20.00, max=60.00
key=HN,  count=1, sum=70.00, min=70.00, max=70.00
```

The global stage only merges two HCM partials and two HN partials:

```text
HCM: count = 3 + 2 = 5
     sum   = 175.00 + 80.00 = 255.00
     min   = min(25.00, 20.00) = 20.00
     max   = max(100.00, 60.00) = 100.00

HN:  count = 1 + 1 = 2
     sum   = 30.00 + 70.00 = 100.00
```

This example omits windows/currencies yet shows the principle: **never ship individual events if the final result needs only a small set of mergeable statistics**.

### Pipeline Diagram

```mermaid
flowchart TD
    S["Source data: N records"] --> P0["Worker 0: parse → normalize → local aggregate"]
    S --> P1["Worker 1: parse → normalize → local aggregate"]
    S --> P2["Worker 2: parse → normalize → local aggregate"]
    P0 -->|K0 partials by key| H["Shuffle / repartition by key"]
    P1 -->|K1 partials by key| H
    P2 -->|K2 partials by key| H
    H --> G["Global merge: one summary per key"]
    G --> V["Finalize: average, output version, validation"]
    V --> O["Commit / publish sink"]
```

**Note:** "local" means worker/task/partition scope **before network exchange**, not necessarily one physical process. "Global" means the merge step over **all data in the assigned scope and version**, which itself can run distributed by key rather than on one central server holding every key.

## 3. Variables for Efficiency Analysis

Define:

| Symbol | Meaning |
| --- | --- |
| `N` | Records within a defined batch or measurement scope |
| `P` | Number of source workers/tasks/partitions before shuffle |
| `Nᵢ` | Records received by worker `i` within that scope |
| `K` | Distinct aggregation keys across the **entire** dataset |
| `Kᵢ` | Keys appearing on worker `i` |
| `M = ΣᵢKᵢ` | Emitted partials if each worker emits **one partial per key** |
| `Q` | Active `(key, window)` pairs holding keyed/window state in a stream |
| `Sᵣ` | Average bytes per record shuffled |
| `Sₚ` | Average bytes per partial shuffled |
| `F` | Fan-out factor if one event contributes to multiple groups/windows |
| `R` | Partial flush count per interval if local state flushes repeatedly |

When each event belongs to one aggregation key and each worker emits one partial per local key:

\[
\sum_{i=1}^{P}N_i=N,
\qquad K\le M=\sum_{i=1}^{P}K_i\le N.
\]

This inequality assumes no empty partials, at least one record per local key, and no single input counted into multiple groups. If one event contributes to `F` windows or labels, total **contributions** can reach roughly `NF`; reset variables at the post-fan-out boundary.

Never call `M` "remaining source records": it is the **partial result count**; each partial can represent thousands of events.

### Network Bytes Are the Metric That Matters

Fewer messages do not guarantee fewer total bytes if partials are huge.

- Without pre-aggregation: roughly `N × Sᵣ` shuffle bytes, excluding overhead.
- With pre-aggregation: roughly `M × Sₚ` shuffle bytes, plus key-creation, state, serialization, and flush overhead.

With compact partials and `M ≪ N`, savings can be huge. When `Kᵢ ≈ Nᵢ` so nearly every event creates its own key, `M ≈ N`; because partials add metadata, **shuffle bytes can actually increase**. Enable combiners based on observed cardinality and measured bytes.

### When Local State Flushes Multiple Times

In streaming or spilled batch jobs, a worker may not retain summaries for the entire scope: it flushes repeatedly, emitting **multiple partials for the same key**. Actual `M` is total partials emitted across flushes, not simply `ΣKᵢ` for the whole epoch. Letting `Kᵢ,r` be keys in flush `r` of worker `i`:

\[
M=\sum_i\sum_r K_{i,r}.
\]

Total partials can still remain below raw records, depending on buffer sizes, memory quotas, flush cadence, and key recurrence across flushes.

## 4. Mathematical Conditions for Valid Merging

An aggregation exposes three operations:

1. `add(state, record)`: fold a record into local state.
2. `merge(stateA, stateB)`: combine two states from **disjoint** or properly deduplicated contribution sets.
3. `finish(state)`: compute the sink value, e.g., average from `sum/count`.

With merge operator `⊕` and identity `e`, a clean design satisfies:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\quad\text{(associative)}
\]

\[
a\oplus e=e\oplus a=a
\quad\text{(identity element)}.
\]

This structure is known as a *monoid* when the state space is closed under merge. When partial arrival order is uncontrolled, a helpful extra property is:

\[
a\oplus b=b\oplus a
\quad\text{(commutative)}.
\]

**Associativity** lets you regroup merges. **Commutativity** lets you reorder partials. Frameworks often merge partials in trees, by worker completion order, or after retries; if merging is non-commutative, ordering requires an explicit contract.

### Valid Merge Does Not Mean Duplicate-Safe

Number addition is associative and commutative, yet **not idempotent**:

\[
a + a \ne a
\]

when `a ≠ 0`. Resending a partial `sum=100` twice still inflates global sum by 200, even though both additions are mathematically "right."

In distributed processing, separate:

- **Merge correctness:** combining disjoint, well-defined contribution sets gives the right answer.
- **Delivery correctness:** retries/rebalances do not count the same contributions twice.
- **Publication correctness:** sinks receive one final result or versioned update, never summing multiple snapshots together.

### State Immutability During Merging

An emitted partial should be an **immutable snapshot or have clear ownership transfer**. If a worker keeps mutating a shared `Accumulator` object after sending it, global merge can observe mid-flight changes, causing races or wrong totals. Network serialization usually creates copies, yet in-JVM Java simulations must still guard ownership.

## 5. Which Statistics Can Merge?

| Need | Sufficient Partial State | Merge Operator | Caveats |
| --- | --- | --- | --- |
| Count | `count` | Add counts | Count each logical record once; watch overflow |
| Money sum | `sum` | Add within same currency/scale | `BigDecimal`, rounding/corrections |
| Min/max | `min`/`max` | Take min/max | Clarify comparators and null/empty groups |
| Average | `(sum,count)` | Add sums and counts; **divide at the end** | Never average two unweighted averages |
| Weighted average | `(Σwx,Σw)` | Add both sums | Clarify weight/currency rules and zero weights |
| Variance | State with count/mean/M2 | Use numerically stable merge formula | Never merge two standard deviations directly |
| Exact distinct | ID set or full-identity dedup structure | Set union | Memory grows with distinct IDs |
| Approximate distinct | Compatible mergeable sketch | Merge sketches | Approximate; never use for exact payment ID decisions |
| Top-T | Requires partitioning/scoring conditions | Never assume local top-T suffices | Keys split across workers can be dropped prematurely |
| Exact median/percentile | Full distribution or specialized state | Never merge medians directly | Mergeable sketches carry stated error bounds |
| First/last by revision | `(version,value,tie-break)` | Pick winner via deterministic comparator | Never rely on which worker finishes last |
| Ordered string concat | Sequence/ordering state | Order-preserving merge | Non-commutative; typically expands state |

### Classic Mistake: Average of Averages

Worker A sees 100 transactions averaging 10. Worker B sees 1 transaction averaging 100.

Averaging the two averages:

\[
(10+100)/2=55
\]

is **wrong**. The true global average is:

\[
(100\times10+1\times100)/(100+1)
=1100/101\approx10.89.
\]

Correct partials are `(sum=1000,count=100)` and `(sum=100,count=1)`. Divide only after merging to `(1100,101)`.

### Another Mistake: Combining Per-Worker Top-T

Worker A has key X=100 and key Z=99; worker B has key Y=100 and Z=99. Each worker keeps local top-1, sending only X or Y. Globally:

```text
X = 100
Y = 100
Z =  99 + 99 = 198  ← global top-1!
```

Z vanishes because it missed **every worker's local top-1**. Never slice local top-T and merge into global top-T when **one key receives contributions across workers**. Local candidate pruning is safe only under proven bounding conditions, when keys are uniquely owned by one partition, or when upper bounds are retained.

## 6. Pick the Right Aggregation Key Before Optimizing

A key is not merely `region`. For a revenue pipeline, the key might be:

```text
(tenantId, currency, region, windowStart, ruleVersion)
```

Dropping `currency` turns `100 USD + 100 VND` into a meaningless 200. Dropping `tenantId` mixes tenants. Dropping `windowStart` merges 10:00 and 10:05 data. If rules or reference tables change, old and new partials can mix differing logic.

In Java 17, an immutable `record` fits cleanly:

```java
record WindowKey(
    String region,
    String currency,
    Instant windowStart
) {}
```

In multi-tenant pipelines, include tenant or rule version per contract. Never mutate a key object after inserting it into a `HashMap`; changing hash/equals breaks group lookup.

### Normalize Before Key Creation

`hcm`, `HCM`, and `" HCM "` may denote the same region by policy. If worker A aggregates `"hcm"` and worker B `"HCM"`, partials land under separate keys and fail to merge.

Lock down `normalizationVersion` and apply uniformly: types, UTC/timezones, region codes, currencies, null handling, reference codes, and rounding.

### Should You Group Before Joining?

No single placement fits every join. If output groups by `productCategory` yet category comes only from joining on SKU, you cannot aggregate by category before joining without preserving allocation info. Aggregating by `SKU` before joining **works** if the join is many-to-one with consistent reference versions and linear attribution; if the reference table is one-to-many, has filters/revenue splits, or event-time validity intervals, pre-aggregating before the join can **corrupt results**.

**Rule:** push aggregation ahead of join/filter/transform only when operations are proven **commutative** or the summary keeps everything downstream needs.

## 7. Java 17: Simulating Three Workers and Global Merge

The following example implements two stages in Java 17 without distributed frameworks. It shows workers receiving **disjoint** input partitions, each keeping a local `Map<WindowKey,Summary>`, and a global merge combining partials by key to produce final results. It uses `BigDecimal` for exact money arithmetic, isolates currencies, and assigns event times to 5-minute windows.

The dataset has 12 transactions, three workers, and five global keys. Partial counts per worker are 2, 3, and 3—**8 partials instead of 12 records**. The small scale aids verification; real gains depend on measured bytes, CPU, and cardinality.

Save as `LocalThenGlobalAggregationDemo.java` and run with Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Stream;

public class LocalThenGlobalAggregationDemo {
    record Sale(
        String eventId, String region, String currency,
        BigDecimal amount, Instant eventTime
    ) {
        Sale {
            Objects.requireNonNull(eventId, "eventId");
            region = Objects.requireNonNull(
                region, "region").strip().toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip().toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            Objects.requireNonNull(eventTime, "eventTime");

            if (eventId.isBlank()
                    || !region.matches("[A-Z]{2,10}")
                    || !currency.matches("[A-Z]{3}")
                    || amount.signum() < 0) {
                throw new IllegalArgumentException(
                    "Invalid sale");
            }
        }
    }

    record WindowKey(
        String region, String currency, Instant windowStart
    ) {
        WindowKey {
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(currency, "currency");
            Objects.requireNonNull(windowStart, "windowStart");
        }
    }

    // Immutable, merge-ready partial state.
    record Summary(
        long count,
        BigDecimal sum,
        BigDecimal min,
        BigDecimal max
    ) {
        Summary {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "Summary must be nonempty");
            }
            Objects.requireNonNull(sum, "sum");
            Objects.requireNonNull(min, "min");
            Objects.requireNonNull(max, "max");
        }

        static Summary from(Sale sale) {
            BigDecimal amount = sale.amount();
            return new Summary(1L, amount, amount, amount);
        }

        Summary merge(Summary other) {
            Objects.requireNonNull(other, "other");
            return new Summary(
                Math.addExact(count, other.count),
                sum.add(other.sum),
                min.min(other.min),
                max.max(other.max)
            );
        }

        BigDecimal average() {
            return sum.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP
            );
        }
    }

    static Instant windowStart(Instant eventTime) {
        long second = eventTime.getEpochSecond();
        long start = Math.floorDiv(second, 300L) * 300L;
        return Instant.ofEpochSecond(start);
    }

    static WindowKey keyOf(Sale sale) {
        return new WindowKey(
            sale.region(),
            sale.currency(),
            windowStart(sale.eventTime())
        );
    }

    // Local aggregate: does not retain List<Sale> per key.
    static Map<WindowKey, Summary> aggregateLocal(
        List<Sale> partition
    ) {
        Map<WindowKey, Summary> partial = new HashMap<>();

        for (Sale sale : partition) {
            partial.merge(
                keyOf(sale),
                Summary.from(sale),
                Summary::merge
            );
        }
        return Map.copyOf(partial);
    }

    // Global merge: consumes partials without needing raw Sales.
    static Map<WindowKey, Summary> mergeGlobal(
        List<Map<WindowKey, Summary>> partials
    ) {
        Map<WindowKey, Summary> merged = new HashMap<>();

        for (Map<WindowKey, Summary> partial : partials) {
            for (var entry : partial.entrySet()) {
                merged.merge(
                    entry.getKey(),
                    entry.getValue(),
                    Summary::merge
                );
            }
        }
        return Map.copyOf(merged);
    }

    static Sale sale(
        String id, String region, String currency,
        String amount, String timestamp
    ) {
        return new Sale(
            id, region, currency,
            new BigDecimal(amount), Instant.parse(timestamp)
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Sale> worker0 = List.of(
            sale("e01", "hcm", "VND", "100.00",
                "2026-11-29T10:01:00Z"),
            sale("e02", "HCM", "VND", "50.00",
                "2026-11-29T10:03:00Z"),
            sale("e03", "HN", "VND", "30.00",
                "2026-11-29T10:02:00Z"),
            sale("e04", " HCM ", "VND", "25.00",
                "2026-11-29T10:04:00Z")
        );

        List<Sale> worker1 = List.of(
            sale("e05", "HCM", "VND", "20.00",
                "2026-11-29T10:04:00Z"),
            sale("e06", "HN", "VND", "70.00",
                "2026-11-29T10:02:00Z"),
            sale("e07", "HCM", "VND", "40.00",
                "2026-11-29T10:06:00Z"),
            sale("e08", "HCM", "VND", "60.00",
                "2026-11-29T10:04:00Z")
        );

        List<Sale> worker2 = List.of(
            sale("e09", "HCM", "VND", "30.00",
                "2026-11-29T10:00:00Z"),
            sale("e10", "HN", "VND", "80.00",
                "2026-11-29T10:09:00Z"),
            sale("e11", "HCM", "USD", "8.00",
                "2026-11-29T10:02:00Z"),
            sale("e12", "HCM", "VND", "10.00",
                "2026-11-29T10:01:00Z")
        );

        List<List<Sale>> partitions = List.of(
            worker0, worker1, worker2);

        // Three workers could run in parallel; simulated sequentially
        // here to test merge invariants, not benchmark speed.
        List<Map<WindowKey, Summary>> partials =
            partitions.stream()
                .map(LocalThenGlobalAggregationDemo::aggregateLocal)
                .toList();

        Map<WindowKey, Summary> global =
            mergeGlobal(partials);

        // Oracle: computed directly over all 12 records
        // without per-worker pre-aggregation.
        List<Sale> all = partitions.stream()
            .flatMap(List::stream)
            .toList();
        Map<WindowKey, Summary> direct =
            aggregateLocal(all);

        check(global.equals(direct),
            "Local/global aggregate differs from direct");

        // Reordering PARTIALS on merge must stay valid because
        // count, sum, min, and max are designed to be mergeable.
        List<Map<WindowKey, Summary>> reversed =
            new ArrayList<>(partials);
        Collections.reverse(reversed);
        check(global.equals(mergeGlobal(reversed)),
            "Merge order changed result");

        int partialCount = partials.stream()
            .mapToInt(Map::size)
            .sum();

        check(partials.get(0).size() == 2
                && partials.get(1).size() == 3
                && partials.get(2).size() == 3,
            "Unexpected local cardinality");
        check(all.size() == 12
                && partialCount == 8
                && global.size() == 5,
            "Wrong record/partial/key count");

        long counted = global.values().stream()
            .mapToLong(Summary::count)
            .sum();
        check(counted == all.size(),
            "Conservation of event count failed");

        Instant start = Instant.parse(
            "2026-11-29T10:00:00Z");
        WindowKey key = new WindowKey(
            "HCM", "VND", start);
        Summary hcm = global.get(key);

        check(hcm != null
                && hcm.count() == 7L
                && hcm.sum().compareTo(
                    new BigDecimal("295.00")) == 0
                && hcm.min().compareTo(
                    new BigDecimal("10.00")) == 0
                && hcm.max().compareTo(
                    new BigDecimal("100.00")) == 0
                && hcm.average().compareTo(
                    new BigDecimal("42.14")) == 0,
            "Wrong HCM/VND window aggregate");

        WindowKey usd = new WindowKey(
            "HCM", "USD", start);
        check(global.get(usd).sum().compareTo(
                new BigDecimal("8.00")) == 0,
            "Currency must remain separated");

        System.out.println("Input records=" + all.size());
        System.out.println("Local partial groups=" + partialCount);
        System.out.println("Global groups=" + global.size());
        System.out.println(
            "HCM/VND 10:00: count=" + hcm.count()
            + " sum=" + hcm.sum()
            + " avg=" + hcm.average()
            + " min=" + hcm.min()
            + " max=" + hcm.max()
        );
        System.out.println("Validation: PASS");
    }
}
```

Expected output:

```text
Input records=12
Local partial groups=8
Global groups=5
HCM/VND 10:00: count=7 sum=295.00 avg=42.14 min=10.00 max=100.00
Validation: PASS
```

### 7.1. How Data Flows Through Two Stages

| Worker | `Nᵢ` transactions | `Kᵢ` partials emitted | Present Keys |
| --- | ---: | ---: | --- |
| Worker 0 | 4 | 2 | HCM/VND/10:00; HN/VND/10:00 |
| Worker 1 | 4 | 3 | HCM/VND/10:00; HN/VND/10:00; HCM/VND/10:05 |
| Worker 2 | 4 | 3 | HCM/VND/10:00; HN/VND/10:05; HCM/USD/10:00 |
| **Total partials** | **12** | **8** | **5 globally distinct keys** |

One partial is not one source record. Worker 0's `HCM/VND/10:00` partial represents **three** transactions sharing that key. After global merging, that summary covers seven transactions totaling `295.00`, min `10.00`, max `100.00`, and average `42.14` under the final rounding policy.

### 7.2. Why Direct Verification Matters

`direct` scans all 12 records in one map. `global` merges local maps. If the two diverge, the local stage may have dropped records, used wrong keys, miscomputed windows, or merged summaries erroneously.

Reversing the partial list and re-checking verifies **commutativity on this specific dataset**, yet does not replace general proofs or broad testing. The program intentionally avoids relying on `HashMap`/`Map.copyOf` iteration order to print full reports.

### 7.3. Key Assumptions of the Example

- Each event has a distinct ID with no duplicates or corrections; the three partitions hold **disjoint** input sets.
- Each event belongs to one 5-minute tumbling window with no fan-out.
- Currency and region are normalized; `BigDecimal` uses matching scale with no FX conversion.
- Every partial is immutable and merged **once**.
- No network, brokers, checkpoints, sink transactions, retries, or watermarks exist here.
- Input `List`s hold everything for demo purposes so overall memory is `O(N)`, even though **each aggregate's state** scales only with local key count.
- Timestamps are UTC `Instant`s; windows are fixed 300-second buckets rather than timezone business days.
- `mergeGlobal` receives partials from the **same aggregation scope and rule/reference version**. Never sum outputs from two runs of the same input as independent datasets.

**Never call this example end-to-end exactly-once.** It proves algebraic merging and invariants over simulated data, whereas crash/retry durability belongs in real infrastructure.

## 8. Java Collections and Stream API: Picking the Right Collector

### 8.1. Default `groupingBy` Can Retain All Records

```java
Map<WindowKey, List<Sale>> byKey = sales.stream()
    .collect(Collectors.groupingBy(
        LocalThenGlobalAggregationDemo::keyOf
    ));
```

The default collector retains a list of records per key, costing `O(N+K)` references. When you need only count/sum/min/max, retaining lists defeats local pre-aggregation's RAM savings.

### 8.2. Retain Only Needed State via Downstream Collectors

For simple counting:

```java
Map<WindowKey, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        LocalThenGlobalAggregationDemo::keyOf,
        Collectors.counting()
    ));
```

Count state scales with `K` keys, avoiding record lists. For multiple metrics, build a local accumulator via `Collector.of`, or loop with `Map.merge` as in the main example.

For a mutable collector:

```java
record ImmutableSummary(long count, BigDecimal sum) {}

static final class Acc {
    long count;
    BigDecimal sum = BigDecimal.ZERO;

    void add(BigDecimal amount) {
        count = Math.addExact(count, 1L);
        sum = sum.add(amount);
    }

    Acc combine(Acc other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    ImmutableSummary finish() {
        return new ImmutableSummary(count, sum);
    }
}
```

`Acc` here is **state owned by the collector/task**. Never use a shared `static Acc` across keys/workers or reuse one mutable instance across concurrent runs. This snippet illustrates an accumulator; the main code in Section 7 uses immutable `Summary` records for straightforward verification.

### 8.3. `parallelStream` Does Not Automatically Cut Network Shuffles

```java
Map<String, Long> byRegion = sales.parallelStream()
    .collect(Collectors.groupingBy(
        Sale::region, Collectors.counting()
    ));
```

Within one JVM, `parallelStream` splits work across threads and combines results. Yet the Java Stream API **does not create a cluster or network shuffle**. Distributed designs must specify partial emission, partition keys, serialization, transport, retries, and checkpoints.

With parallel collectors, thread-local maps/accumulators can raise peak RAM and merge cost. Never assume `parallelStream` is faster on every workload; measure CPU, allocation/GC, key sizes, and contention.

### 8.4. Why `toConcurrentMap` Does Not Solve Everything

Concurrent maps allow safe multi-threaded updates under their API contract, yet neither block duplicate events nor guarantee durable snapshots across process crashes. Keyed state mutations must still be atomic and isolated across jobs. For event-time window correctness, you must also manage watermarks, allowed lateness, and cleanup.

## 9. Complexity: Less Shuffle vs. More CPU, State, and Serialization

Assuming good hashing, one group per event, and bounded-size accumulators:

**Without pre-aggregation:**

- At least `N` records processed pre-shuffle; nearly `N` records shipped over the network.
- Global hash-group stage runs in roughly `O(N)` expected time for updates.
- Global owners hold `O(K)` state, yet must receive and deserialize all `N` records.

**With local pre-aggregation:**

- Each worker updates local maps across `Nᵢ` events; `O(N)` expected total CPU for local updates.
- Local state on worker `i` is `O(Kᵢ)` when summaries are bounded-size.
- Emits `M=ΣKᵢ` partials (assuming one flush per worker).
- Global merge runs in `O(M)` expected time with `O(K)` result state.
- Adds CPU/bytes for partial serialization, two-tier hash lookups, and possibly local state checkpoints.

Relative comparison:

\[
\begin{aligned}
\text{NoPreAgg network records} &\approx N,\\
\text{PreAgg network partials} &\approx M,\\
\text{Count reduction ratio} &= N/M\quad(M>0).
\end{aligned}
\]

In the Java demo, `N/M=12/8=1.5` illustrates message reduction. With one million events across 20 keys per worker on 10 workers, one flush per worker emits ~200 partials instead of one million events—yet that is an **ideal case**, ignoring partial sizes, repeated flushes, skew, and state overhead.

### When Optimization Backfires

If grouping by `eventId` where nearly every event is unique, `Kᵢ ≈ Nᵢ`. Workers still pay to allocate maps/summaries and ship nearly `N` partials carrying heavier metadata than raw records; runtime can **get worse**.

If a summary embeds a record list, huge ID set, or heavy sketch, message counts drop while network bytes may stay high or grow. Measure:

\[
\text{shuffleByteRatio} =
\frac{\text{bytesWithoutPreAgg}}
{\text{bytesWithPreAgg}},
\]

not `N/M` alone.

### Load and Key Skew

A hot key may receive 70% of events. Local pre-aggregation shrinks shuffle volume for that key, yet if a local worker still processes 70% of updates into one accumulator, that worker can bottleneck. You can shard/salt locally and merge by key when semantics permit, while preserving isolation, dedup, revision rules, and state limits.

Conversely, the global owner of a hot key receives one partial per worker instead of millions of raw events, slashing merge load dramatically.

## 10. Place Pre-Aggregation Before or After Other Steps?

Typical pipeline order:

```text
Read / parse
  → validate / normalize
  → dedup / resolve version
  → enrich / join as needed
  → filter per policy
  → keyBy(tenant, currency, region, window)
  → LOCAL AGGREGATE
  → shuffle by key
  → GLOBAL MERGE
  → finalize / validate
  → sink transaction or upsert
```

This is a **reference placement**, not a rigid order for every pipeline.

| Stage | What Must Hold Before Pushing Aggregate Past It |
| --- | --- |
| Validation | Never fold schema/currency-invalid records into summaries and lose traces |
| Normalization | Workers must share identical canonical key/rule versions |
| Dedup | Logical duplicates must be eliminated at full scope; local dedup fails if duplicates span workers |
| Version resolution | Never sum both old and revised states if contract tracks current state only |
| Filtering | Does policy need per-record fields or can it derive from summaries? If not, filter first |
| Many-to-one join | Aggregate can move earlier if join keys/versions and values remain intact |
| One-to-many join | One input multiplies outputs; pre-agg must account for fan-out accurately |
| Grouping/windowing | Key must retain every dimension needed globally |
| Currency conversion | Pre- vs. post-FX sums can differ if rates vary by event time or round per record |
| Sink | Global stage must emit versions/commits preventing double-counting on partial retries |

### Local Dedup Is Insufficient for Cross-Worker Duplicates

Suppose event `pay-007` arrives on worker A and is replayed on worker B. With separate local `HashSet`s, both treat it as first-seen and add `+100`. Global merge sees two partials and sums `200`.

Fix via **repartitioning by identity** so one resolver sees all copies of an ID, a transactional/idempotent dedup store, or a source protocol guaranteeing disjoint contributions across acknowledged scopes. Saying "dedup before local aggregate" fails unless dedup scope covers cross-partition duplicates.

### Never Group Away Keys Needed for Downstream Logic

If aggregating by `region` yet later needing to exclude transactions by `merchantStatus`, a `(count,sum)` partial has already lost merchant identity. Either include merchant in the key or move the filter earlier, balancing state size against semantics.

If you also need per-transaction error analysis for quarantine, emit a **decision ledger/side output** before discarding raw input details.

## 11. Streaming: Local Partials by Window and Flush Timing

Finite batches can hold local summaries until chunk/partition end. Streams have no natural "end of data": you must decide **when to flush partials**.

Common triggers:

1. **Micro-batch/epoch:** process bounded source offsets per batch, emit per-key partials, then commit.
2. **Processing-time flush:** emit snapshots or deltas periodically—explicitly declare which.
3. **Count/size threshold:** flush when local state exceeds key/byte bounds; same key can span multiple flushes.
4. **Event-time trigger:** emit by watermark/window while still handling late events after on-time emission.
5. **Coordinated checkpoint:** align source positions, local state, and partial outputs via engine barriers/transactions.

**Always distinguish partial snapshots from partial deltas.**

- **Snapshot:** `sumSoFar=100`, then `sumSoFar=120`. Global summing both produces 220 (wrong).
- **Delta:** `+100`, then `+20`. Global summing each delta once yields 120.
- **Versioned upsert:** global replaces snapshot v1 with v2, or computes diff `+20` and updates.

A system may combine all three, yet must never mix them without explicit metadata.

### Local and Global State May Hold the Same Key Simultaneously

Window `[10:00,10:05)` for a region can hold partials on three workers while global state holds the merged window summary. Late records can arrive after on-time emission.

Budget both:

\[
Q_{\mathrm{local}} =
\sum_i \text{active key-windows on worker }i,
\]

and `Q_global` for key-window pairs at the merge stage. When an idle/slow input holds back the watermark, windows stay open longer than expected.

TTL and allowed lateness must accommodate:

- Late upstream arrivals.
- Crash retries/replays.
- Dedup state preventing duplicate partials.
- Already-emitted windows still open to corrections.
- Source/sink replay and retention horizons.

Never evict local state prematurely just to save RAM if global retractions/corrections still depend on it.

## 12. Watermarks and Late Data in Two-Stage Aggregation

Consider 5-minute window `[10:00,10:05)` for a region:

1. Worker A sees 100 and emits partial v1 on trigger.
2. Worker B sees 50 and emits partial v1.
3. Global merges to 150 and emits on-time output.
4. A late event at event time 10:03 later reaches Worker A, raising A's true total to 120.

If Worker A emits a **new snapshot 120**, global must not compute `150 + 120`. Instead, global must either:

- Replace A's partial from 100 to 120, bringing the global total to 170; or
- Apply delta `+20` (uniquely identified / exactly-once per contract), updating 150 to 170.

If the late event is a **correction** revising an amount from 100 to 120 or changing region, updates must subtract the old contribution and add the new one. Blindly "merging new sums" fails without prior-contribution tracking.

### A Watermark Does Not Prove Every Worker Finished Sending Partials

Engines coordinate watermarks and checkpoints, yet a watermark alone does not prove sinks committed all outputs. Global stages may wait on partials across active sources/windows, barriers, or input progress to fire accurately.

Idle partitions can pin the minimum watermark. Marking them idle advances watermarks, yet resuming partitions with late data requires corrections or side outputs. Separate:

- **On-time aggregate**: result when first eligible to trigger.
- **Late update**: revised result within allowed lateness.
- **Cleanup**: end of state/output responsibility per policy.

## 13. Retries, Partial IDs, and Correctness on Worker Restarts

A classic failure:

```text
worker A (partition p0, epoch 12)
  -> partial HCM sum=100
  -> global receives and adds 100
  -> worker A crashes before receiving confirmation

retry A' reruns p0, epoch 12
  -> partial HCM sum=100
  -> global receives and adds another 100   # WRONG
```

Associativity/commutativity of `BigDecimal.add` does not stop this. Avoiding double-counting requires identifying the **logical contribution**, not just attempt names.

### Two Common Design Strategies

**Strategy 1 — Epoch-based exactly-once/transactional commits.**

- Source offset/partition range defines contribution scope.
- Local state/partials become visible only upon successful checkpoint/transaction.
- Global sees one valid partial set per source scope under a valid owner/epoch.
- Final sink commits synchronize with confirmed progress per framework capabilities.

**Strategy 2 — Idempotent upsert for uniquely identified partials.**

Key partials as:

```text
(jobId, sourcePartition, sourceRangeOrEpoch,
 groupKey, partialVersion)
```

Or use a logical key omitting `attemptId` for a versioned snapshot, paired with **fencing/owner epochs** to block stale attempts from overwriting. When the same logical partial is resent, global recognizes and **ignores the duplicate contribution**. When a newer version replaces an older one, apply the delta or replace the versioned snapshot.

**Note:** if every retry mints a fresh `attemptId` and global treats each attempt as an independent partial, duplicates still sum. Attempt IDs aid tracing and fencing, yet never replace **logical contribution IDs**.

### Uncertain Commit Outcomes

A worker sends a partial and times out waiting for a reply. The partial **may already be committed** with a lost ACK. Never assume non-commit and blindly add again. Check contribution/commit markers, or perform an idempotent retry with the same logical ID.

### Fencing During Rebalance

When partition `p0` moves from worker A to B, worker A can still deliver late callbacks. Global/sink must verify owner epochs/generations to accept only valid contributions and prevent stale attempts from overwriting newer snapshots. If partials from both owners slipped in, run reconciliation to prevent duplicates or overlapping offset ranges.

## 14. Controlling Merge Precision

### `BigDecimal`, Scale, and Rounding

Adding `BigDecimal` values in the same currency is exact in decimal arithmetic, yet **rounding policies must still be locked down**. Rounding per event, per partial, or only globally can yield different totals when taxes, FX rates, or fees introduce fractional digits.

If business rules define "fees rounded per transaction," round before adding. If "round final total," preserve full precision until `finish()`. Never alter rounding placement merely to optimize shuffles.

### `double` and Bit-for-Bit Reproducibility

IEEE 754 `double` addition is not bit-for-bit associative due to rounding. Two merge trees can differ by a few ULPs despite representing the same mathematical sum. For approximate statistics, document tolerances and error-reduction techniques; for exact money, use `BigDecimal` or integer minor units per policy.

### Min/Max with Ties

If you only want the minimum value, `min(a,b)` merges cleanly. If you need "which record holds the min," keep `(value,eventTime,eventId)` with a deterministic tie-breaking comparator. When two workers tie on min, picking by completion order causes audit results to drift on replay.

### Mean and Variance

Mean requires `(sum,count)`. Variance can use `(count,mean,M2)` with a numerically stable combine formula. **Never** average two local variances; differences between group means also contribute to overall variance.

## 15. Key Partitioning, Hot Keys, and Multi-Tier Partial Aggregation

When data is already partitioned by group key, all records for a key land on one worker. The global stage may simply collect each key's result without merging multiple same-key partials. For hot keys, however, one owner can overload.

One strategy is **local shard/salt aggregation followed by global merging**:

```text
input key=HCM
     ↓
shard (HCM,0)   shard (HCM,1)   shard (HCM,2)
     ↓               ↓               ↓
 local partial0   local partial1   local partial2
             \       |        /
                  merge HCM
                     ↓
               final HCM
```

Requirements: valid merge operator, each event routed deterministically to one logical shard within scope, no drops/duplicates, and corrections able to locate/retract prior contributions.

### Tree-Based Combining

Instead of every worker sending directly to one global coordinator, insert an intermediate tier:

```text
P workers → local partial → rack/region combiner
          → key-owner global merge → sink
```

Each tier adds CPU/state/latency yet can cut bytes across costly network links and shrink global message counts. Net gain depends on data placement, key counts, hot keys, partial sizes, and batch/flush cadence.

Never drop **currency/tenant/rule version** just to shrink key count; that changes data semantics rather than optimizing validly.

## 16. Memory Management, Flushing, and Backpressure

Local pre-aggregation replaces keeping `N` raw records with `Kᵢ` accumulators. Yet if `Kᵢ` is huge or an accumulator holds a massive ID set, state can still OOM.

Mitigations:

| Strategy | Benefit | Trade-off |
| --- | --- | --- |
| Hold map until micro-batch end | Fewer partial emissions | Peak RAM scales with local key count |
| Flush by key/byte threshold | Caps RAM, reduces OOM | Same key emits multiple partials; higher merge/I/O |
| Spill partials to disk | Offloads pressure to disk | Serialization/I/O, quotas, cleanup, and recovery |
| Partition local hash map | Splits load across worker threads | More local merges and contention |
| Upstream backpressure | Prevents unbounded ingest | Higher latency / source backlog |
| Hot-key salting | Relieves single-owner bottleneck | Extra merge tier, complex routing/revisions |
| Adaptive combine | Bypasses pre-agg on high-cardinality keys | Needs metrics and stable switching thresholds |

### Byte and Key Quotas

Capping `maxKeys` bounds entry count only; a key whose accumulator holds a `HashSet` of millions of IDs still consumes massive RAM. Track:

- `local_state_bytes`, `local_key_count`, `partial_bytes`.
- `peak_memory`, `allocation_rate`, `gc_pause`.
- `spill_bytes`, `spill_file_count`, `disk_quota_remaining`.
- `flush_count`, `partial_records_sent`, `shuffle_bytes`.
- `backpressure_wait`, `processing_lag`, `checkpoint_duration`.

### Once Summaries Hit Disk, Are Raw Events Still Needed?

If partials suffice for business output and replay/lineage are guaranteed elsewhere, the global stage may not need raw events. Yet for audit trails, debugging, revision corrections, or backfills under new rules, **partials cannot replace source history**. Maintain proper source/audit retention and access; never delete raw sources merely because summaries exist.

## 17. Batch, Streaming, and Distributed: Differing Consistency Boundaries

| Aspect | Bounded Batch | Continuous Streaming | General Distributed Processing |
| --- | --- | --- | --- |
| Contribution scope | File/chunk/manifest and `runId` | Offset range, epoch, window/key | Partition/task attempt and owner |
| When partials emit | End of chunk or spill | Trigger/size/checkpoint flush | Per shuffle/combiner strategy |
| Completeness | Verified via end-of-batch manifest | Requires progress/watermarks/late policy | Requires aligned partitions/attempts |
| Retry protocol | Rerun chunk/job with idempotent staging | Replay from checkpoint | Fencing, attempts, owner epochs |
| State | Local `Kᵢ` then global `K` | Local/global key-window state | Can be distributed and replicated |
| Primary costs | CPU, spill, network shuffle | Throughput, lag, state, checkpoints | Key skew, shuffle, serialization |
| Output | Validated/committed report | Upserts/deltas/retractions over time | Transactional/idempotent sinks |
| Verification | Compare direct batch oracle | Check replay/epoch/window invariants | Partition merge checks and fault injection |

A single architecture can span all three columns: multi-worker micro-batch streaming still uses local combiners, windows, shuffles, checkpoints, and versioned sinks.

### Never Treat "Earliest-Arriving" Partial as Authoritative

In distributed jobs, workers retry and run speculative execution. If global adds every partial received, it may add two copies of one logical range. If it naively picks "earliest partial," it may pick an uncommitted attempt or wrong rule version. Select by **logical work unit, version, and commit authority**, not message arrival time.

## 18. Verification via Invariants and Empirical Measurement

To prove pre-aggregation **never alters data**, check both counts and values at the proper scopes.

### Invariant 1 — Conservation of Contributions

For valid, deduplicated records where each event belongs to one group:

\[
\sum_{g}\mathrm{count}_{global}(g)
=N_{\mathrm{accepted}}.
\]

If an event contributes to `F` sliding windows or multiple labels, the right-hand side must be **contribution count**, not raw record count. When groups update via corrections, final counts rise or fall with logical state.

### Invariant 2 — Total Value per Currency

For each currency `c` under the same policy:

\[
\sum_{g:\,\mathrm{currency}(g)=c}
\mathrm{sum}_{global}(g)
=
\sum_{\mathrm{accepted\ events\ in\ }c}\mathrm{amount}.
\]

Never sum across differing currencies into a meaningless combined total. If converting currencies, lock FX rates by timestamp and rounding policy.

### Invariant 3 — Two-Stage Equals Direct Aggregation

\[
\mathrm{merge}\bigl(
\mathrm{local}(D_1),\ldots,\mathrm{local}(D_P)\bigr)
=
\mathrm{direct}(D_1\cup\cdots\cup D_P)
\]

when `Dᵢ` are disjoint contribution sets under identical rules/versions. Never take the set union of a **multiset containing duplicates** and treat it as a unique ID set.

### Invariant 4 — Partitioning Invariance

Re-splitting the same input multiset across different partitions, running local aggregates, and merging properly must produce identical final results for **associative and commutative** merges. With floats, verify within tolerance/precision policies; if winner selection depends on source order, preserve sequences/tie-breakers instead of expecting invariance across unresolved conflicts.

### Invariant 5 — Replay Never Double-Counts

Resending an already-committed source range's partial with the same logical contribution ID leaves the global result **unchanged**. Sending a newer version of that partial replaces or updates by delta per contract rather than summing snapshots twice.

### Invariant 6 — Correct Windows and Lateness

Every valid event contributes to the window determined by **event time**, not when its partial reached global. Late events and corrections must follow declared watermark/retention/sink-version policies; worker retries must never "shift windows."

### Performance Experiments to Run

| Experiment | Held Fixed | Varied | Measure |
| --- | --- | --- | --- |
| Few keys, many rows | N, P, schema | Small K | M, shuffle bytes, CPU, latency |
| Nearly unique keys | N, P, payload | K ≈ N | Pre-agg overhead, peak memory |
| Key skew | N, K | Uniform → one hot key | Worker lag, global merge bottleneck |
| Partial size | N, K | Count-only → heavy summary | Serialized bytes and network |
| Flush cadence | Source/rules | Frequent vs. rare flushes | Actual M, RAM, checkpoints |
| Worker count | N, K | Increasing P | `ΣKᵢ`, shuffle cost, speedup |
| Window count | Event rate, K | Active windows increasing | Q, state bytes, checkpoints |
| Overlapping retries | Input/rules | Fault injection | Partial dedup, final accuracy |
| Late corrections | Windows/rules | Late/revised events | Upserts/retractions, final sums |
| Combiner on/off | Same input snapshot | Algorithm | Throughput, network, GC, correctness |

**When benchmarking**, compare more than `records shuffled`: compare **actual bytes**, serialization/deserialization, heap, spill counts, local/global CPU, p95/p99 latency, and accurate monetary totals. Cutting network traffic while doubling local CPU can hurt if CPU is the true bottleneck.

## 19. Common Design Pitfalls

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Default `groupingBy` retaining lists | Keeps N references, risks OOM | Use collectors retaining only needed accumulators |
| Averaging averages directly | Wrong when groups differ in size | Merge `(sum,count)`, divide at finalize |
| Mixing currencies | Meaningless revenue | Keep currency in key or convert per policy |
| Local dedup assuming global uniqueness | Cross-worker duplicates double-count | Dedup across full identity/delivery scope |
| Pre-aggregating before raw-field filter | Filtering info lost | Filter earlier or keep required fields in summary |
| One-to-many join after pre-agg without cardinality check | Inflated money/counts | Verify join contracts and fan-out |
| Per-worker top-1 merged as global top-1 | True overall winner can be dropped | Prove pruning bounds or retain sufficient candidates |
| Summing multiple partial snapshot versions | Double-counting | Upsert snapshots or apply uniquely identified deltas |
| Summing partials from retried attempts | Double-counting despite associative addition | Logical contribution IDs, transactional commits/fencing |
| Arrival/completion order picks winner | Output varies with worker timing | Use revisions/sequences and deterministic comparators |
| Single global aggregator for all keys | Global bottleneck | Repartition by key, multi-tier fan-in |
| Dropping all `eventId`s post-pre-agg | Impossible to audit, dedup, or correct | Retain source/audit lineage per contract retention |
| Unbounded local state with high K | OOM, oversized checkpoints | Quotas, flushes, spill, backpressure |
| Using processing time instead of event time | Events land in wrong windows | Preserve `Instant` and window keys |
| Premature idle marking under backpressure | Watermark jumps past valid backlog | Detect idle from source progress |
| Evicting state immediately at on-time firing | Cannot correct late events | Set appropriate TTL/allowed lateness |
| Relying on `Map.copyOf` iteration order | Non-deterministic output formatting | Sort keys when ordered publication is needed |
| Checking speed only, not totals | Fast optimization losing money/records | Direct oracle, per-currency invariants |
| Merging `double` expecting bit-identical results | Merge-tree rounding drift | Tolerance policy or exact decimal arithmetic |
| Deleting checkpoints alongside spill | Recovery impossible | Separate ownership/retention boundaries |

## 20. Practice Exercises

A DATA_PROCESSING platform ingests 50 million transaction events per day across 24 partitions. Each event carries:

```text
tenantId, eventId, revision, region, currency, amount,
productId, eventTime, partitionId, offset
```

Goal: compute `count`, `sum`, `min`, `max`, and `average` by `(tenantId,region,currency,5-minute-window)`. Some events arrive late, revisions replace older versions, and product category requires joining an event-time versioned reference table. 32 workers run across machines; two workers occasionally retry the same logical source range.

Tasks:

1. Diagram the pipeline from parse/normalize, dedup/resolver, join, and filter to local aggregate, shuffle, global merge, and sink. Mark the **pre-aggregation point** and justify its placement.
2. Define `N`, `P`, `K`, `Kᵢ`, `M`, and `Q` with units and measurement boundaries. Estimate shuffled records/bytes with and without combiners.
3. Design `WindowKey` including all required dimensions and rule/reference versions or metadata. Explain why currencies and tenants must never mix.
4. Design a mergeable `Summary` for `count,sum,min,max,average`; prove average must divide `sum/count` rather than averaging worker averages.
5. Evaluate aggregating before vs. after joining product reference data. If product category changes over event time or the join is one-to-many, what extra fields must be kept?
6. Construct two test datasets with identical `N` but vastly different `K`; compare partial counts, state bytes, shuffle bytes, and serialization cost.
7. Construct a case where every worker's local top-1 **excludes the global top-1**. Explain why local top-1 fails as a general pre-aggregation.
8. Design partial IDs, checkpoints, and owner fencing so retrying the same source range never double-counts revenue. Distinguish **snapshots** from **deltas**.
9. Trace a late event updating an already-emitted window and a revision moving a transaction from HCM to HN; design accurate upserts/retractions.
10. Analyze a hot key receiving 80% of events. Propose sharding/two-tier merging and the invariants needed to preserve ordering and identity.
11. Establish quotas for `localKeys`, `stateBytes`, `spillBytes`, flush counts, and backpressure. When local state fills up, what must the pipeline do instead of dropping data?
12. Write Java 17 code using `Map.merge` and `BigDecimal` comparing direct vs. local/global results across randomized partitions of the same snapshot.
13. Propose at least ten tests covering empty input, `K ≈ N`, cross-partition duplicates, conflicting revisions, late events, merge order, retries, watermarks, spill, and sink timeouts.
14. Design a dashboard displaying `inputRecords`, `partialRecords`, `shuffleBytes`, `globalKeys`, `hotKeyFraction`, `checkpointAge`, `lateCorrections`, and `outputAmountByCurrency`; note which metrics may overlap.
15. Draft a concise *decision record* specifying when to enable/disable combiners per stage, correctness preconditions, and metric thresholds.

**Completion criteria:** a reviewer can identify **what is being merged, which key defines scope, whether partial state is sufficient, which contributions are counted once, when global output can publish, and how much network/state is truly saved**.

## Key Takeaways

**Local aggregation before global merging shrinks shuffles when many records on the same worker share keys.** Instead of shipping individual records, workers send partial state; the global stage merges them into final summaries. Gains depend on `N`, `Kᵢ`, flush frequency, partial size, and hot-key skew—not worker count alone.

In DATA_PROCESSING, include tenant/currency/window/version in keys; resolve validation, dedup, filtering, and joins cleanly before discarding raw detail; retain mergeable state such as `(sum,count,min,max)` and finalize averages only at the end. **Merge associativity does not prevent retries from double-counting**, so partials need logical IDs, checkpoints/owner fencing, and idempotent/transactional sinks. In streaming, distinguish deltas from snapshots and plan for late corrections and state retention. **Strong pre-aggregation cuts transfer and state costs while proving final accuracy against direct aggregation, contribution invariants, and safe replay.**

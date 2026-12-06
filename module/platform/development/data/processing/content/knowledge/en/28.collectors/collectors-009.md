# Finalizing Results with collectingAndThen

> **Chapter:** Collector  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguish batch, streaming, and distributed processing while controlling state, time windows, backpressure, errors, and result verification.

A pipeline receives orders, looks up customers, groups revenue, and returns a report. During accumulation, mutable structures such as `ArrayList`, `HashMap`, or a `(count,sum)` accumulator are convenient to update. Downstream callers, however, may require an **unmodifiable snapshot**, sorted, checked for invariants, and carrying clear metadata. Returning a mutable collection directly lets subsequent code alter report data; copying too early complicates summation and parallel execution.

`Collectors.collectingAndThen(downstream,finisher)` addresses this exact boundary: **collect using an existing collector, then apply a finishing step to the result produced by that collector**.

```java
List<String> ids = Stream.of("o3", "o1", "o2")
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        list -> {
            list.sort(Comparator.naturalOrder());
            return List.copyOf(list);
        }
    ));
// ["o1", "o2", "o3"], cannot add/remove/set.
```

**Important note:** the finisher does not run per element like `map`. It runs on the collector's result at its **exact scope**: the whole collect pass, or per group when nested inside `groupingBy`. An in-RAM result—even if immutable—is not yet committed or published data.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain `Collector<T,A,R>` and the signature of `collectingAndThen` producing finished type `RR`.
2. Distinguish `supplier`, `accumulator`, `combiner`, and `finisher` in sequential and parallel runs.
3. Explain why `IDENTITY_FINISH` is stripped from a collector wrapped by `collectingAndThen`.
4. Combine `toList`, `toCollection`, `mapping`, `groupingBy`, `partitioningBy`, `counting`, `reducing`, and `maxBy`.
5. Produce unmodifiable lists/maps, sort, compute averages from sum/count, assert invariants, and wrap business DTOs.
6. Distinguish a **per-group** finisher from a **whole-report** finisher.
7. Identify risks around nulls, empty inputs, ordering, shallow immutability, mutability, copy costs, and parallelism.
8. Write a Java 17 example covering customer references, order dedup, multi-dimensional grouping, finishers, and reconciliation.
9. Explain finisher boundaries in batch/streaming/distributed pipelines, retries/checkpoints, and publication.
10. Design tests, metrics, and error handling for finalized yet uncommitted results.

## 2. Structure of a Collector

`Collector<T,A,R>` uses three type parameters:

- `T` is the input element type.
- `A` is the accumulator state, typically mutable and owned by the reduction.
- `R` is the final result type after finishing.

| Component | Role | Example |
| --- | --- | --- |
| `supplier()` | Create a fresh accumulator | `ArrayList::new`, `SummaryAcc::new` |
| `accumulator()` | Fold one element into state | `list.add(e)`, `acc.add(e)` |
| `combiner()` | Merge two partial accumulators | `left.addAll(right); return left` |
| `finisher()` | Convert accumulator into result | `List.copyOf`, `acc.freeze()` |

```mermaid
flowchart LR
    S["Stream of T"] --> A["Accumulate partial A"]
    A --> C["Combine partial A"]
    C --> F["Finish A to R"]
    F --> R["Final result R"]
```

Never assume the combiner runs only once or the supplier is invoked only once. On parallel streams, the framework may allocate many partial accumulators. A valid Collector needs a **fresh supplier**, an accumulator respecting ownership, and a combiner preserving aggregation semantics.

## 3. Signature of collectingAndThen

```java
public static <T, A, R, RR> Collector<T, A, RR>
    collectingAndThen(
        Collector<T, A, R> downstream,
        Function<R, RR> finisher
    )
```

- `downstream` accepts `T` and finishes into `R`.
- `finisher` receives the **final `R`** and converts it into `RR`.
- The returned collector accepts `T` and yields `RR`.
- It can change result types: `List<T> → Report`, `Optional<Order> → String`, `SummaryAcc → Summary`, `Map<K,V> → Snapshot`.

### Do Not Confuse with map

```java
List<String> a = Stream.of(" hcm ", " hn ")
    .map(String::strip)
    .toList();

List<String> b = Stream.of(" hcm ", " hn ")
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        list -> list.stream().map(String::strip).toList()
    ));
```

`map` transforms **each input element**; B's finisher runs on **the already-collected list**. Pushing per-element transformations into a finisher materializes an extra list unnecessarily and makes isolating per-record data errors harder.

### Where Does the Finisher Run?

```text
stream.collect(collectingAndThen(...))
  → finisher runs on the final result of the collect call

groupingBy(key, collectingAndThen(...))
  → finisher runs once for each populated key

collectingAndThen(groupingBy(...), Map::copyOf)
  → finisher receives the entire finished map
```

When executing in parallel, partial accumulators are combined before the finisher runs. Never use a finisher for work that needs to happen per element.

## 4. Characteristics and IDENTITY_FINISH

`Collector.Characteristics.IDENTITY_FINISH` indicates that the accumulation state can serve directly as the final result. Three-argument `Collector.of(supplier,accumulator,combiner)` carries identity finish.

```java
Collector<String, ?, List<String>> result =
    Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf
    );
```

Because it converts the mutable accumulator into an unmodifiable output, a collector wrapped with `collectingAndThen` **never retains `IDENTITY_FINISH`**.

| Characteristic | Meaning | When Wrapped |
| --- | --- | --- |
| `IDENTITY_FINISH` | Identity finisher can be skipped | Removed |
| `UNORDERED` | Collector does not preserve encounter order | Preserved from downstream if present |
| `CONCURRENT` | Allows concurrent accumulation per contract | Not added automatically; depends on downstream |

Wrapping with `List.copyOf` **does not** make a collector with an unsafe mutable accumulator thread-safe. If the finisher relies on element order, both the downstream collector and source must preserve that order.

## 5. Result Lists: Choosing the Right Contract

```java
List<String> result = ids.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf
    ));
```

| Way to Obtain Result | Mutability | Null Policy |
| --- | --- | --- |
| `Stream.toList()`, Java 16+ | Unmodifiable | Java 17 allows null |
| `Collectors.toList()` | **No guarantee** on mutability/type | Never use as a validator |
| `Collectors.toUnmodifiableList()` | Unmodifiable | Rejects null |
| `collectingAndThen(toList(),List::copyOf)` | Unmodifiable | Rejects null in finisher |
| `toCollection(ArrayList::new)` | Mutable `ArrayList` | `ArrayList` allows null |
| `Collections.unmodifiableList(backing)` | Unmodifiable **view** | Changes to backing list show through |
| `List.copyOf(source)` | Structurally unmodifiable snapshot | Rejects null |

**`List.copyOf` and `Map.copyOf` are only shallowly immutable:** if a value is a `MutableOrder`, anyone still holding a reference can mutate its fields. Use records holding `String`, `BigDecimal`, `Instant`, and defensive copies of nested collections when deep immutability is needed.

If you only need a read-only list with no extra finishing logic, `Stream.toList()` is usually cleaner. Use `collectingAndThen` when you also need sorting, validation, summarization, or building a final DTO.

## 6. Finalizing a Sorted List

```java
List<String> sortedIds = ids.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        values -> {
            values.sort(Comparator.naturalOrder());
            return List.copyOf(values);
        }
    ));
```

A finisher can sort the **working accumulator** before returning an immutable result. When sorting records by amount, include a deterministic ID/revision tie-breaker so results reproduce cleanly. Never rely on `HashMap` key order or worker completion order.

### Top-K Should Not Always Collect and Sort Everything

```java
List<Order> top3 = orders.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        all -> {
            all.sort(byAmountDescending);
            return List.copyOf(
                all.subList(0, Math.min(3, all.size()))
            );
        }
    ));
```

This snippet is illustrative. It retains all N records, sorts in O(N log N), and slices T=3. When N is huge and T is small, a bounded heap with O(N log T) time and O(T) memory is far better. A finisher is a **result transformation point**, not an automatic algorithmic optimizer.

## 7. Post-Collection Validation

```java
record BatchResult(List<String> ids, long count) {}

BatchResult report = ids.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        list -> {
            Set<String> unique = new HashSet<>(list);
            if (unique.size() != list.size()) {
                throw new IllegalStateException(
                    "Duplicate business IDs");
            }
            return new BatchResult(
                List.copyOf(list), list.size()
            );
        }
    ));
```

Import `Set` and `HashSet`. Over a bounded scope, verifying uniqueness in the finisher can work, though building the Set uses O(D) state. For unbounded data or multiple partitions, an in-RAM Set cannot solve durable replay/dedup.

| Check | Right Place |
| --- | --- |
| Parse single record amount/region | `map` to typed validation decision before `collect` |
| Sort/copy result | List finisher |
| Group average from `count/sum` | Group downstream finisher |
| Verify all expected groups, total count/amount | Outer grouping finisher or validation stage |
| Verify all source partitions/offsets | Source manifest/barrier outside collector |
| Sink commit / source ACK | Transaction/checkpoint protocol outside collector |
| Send email/webhook | Durable outbox/separate worker |

If a finisher throws because an invariant failed, terminal `collect` fails. **Any side effects triggered in `map`, `peek`, or the collector do not automatically roll back.** Keep transforms and finishers pure, and move durable writes to a subsequent stage.

## 8. Combining `mapping`, `groupingBy`, and `collectingAndThen`

Problem: group orders by region, returning a sorted, unmodifiable list of order IDs per group.

```java
Map<String, List<String>> idsByRegion =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.collectingAndThen(
                Collectors.mapping(
                    Order::orderId,
                    Collectors.toCollection(ArrayList::new)
                ),
                ids -> {
                    ids.sort(Comparator.naturalOrder());
                    return List.copyOf(ids);
                }
            )
        ));
```

Mechanics:

1. `groupingBy` partitions by key.
2. `mapping` extracts each `Order`'s ID.
3. `toCollection` builds a temporary list per group.
4. The **inner finisher** sorts and freezes the list **for each group**.

The outer Map is still not guaranteed unmodifiable. To freeze the outer structure as well:

```java
Map<String, List<String>> immutable =
    orders.stream()
        .collect(Collectors.collectingAndThen(
            Collectors.groupingBy(
                Order::region,
                Collectors.collectingAndThen(
                    Collectors.mapping(
                        Order::orderId,
                        Collectors.toCollection(ArrayList::new)
                    ),
                    ids -> {
                        ids.sort(Comparator.naturalOrder());
                        return List.copyOf(ids);
                    }
                )
            ),
            Map::copyOf
        ));
```

The **inner finisher** runs per group; the **outer finisher** runs on the finished map. `Map.copyOf` does not guarantee iteration order, so sort entries explicitly before exporting CSVs.

## 9. Absent Groups Are Not Created Automatically

A common mistake is writing `if(count==0) throw` inside a per-group finisher expecting it to catch missing groups. `groupingBy` creates a key only when an element maps to it. If group `HN/VND` is mandatory yet receives zero inputs, **no finisher is ever called for that key**.

```mermaid
flowchart TD
    I["N records"] --> G["groupingBy key"]
    G --> A["Group A accumulator"]
    G --> B["Group B accumulator"]
    A --> FA["Finisher A"]
    B --> FB["Finisher B"]
    FA --> M["Map of finished groups"]
    FB --> M
    M --> V["Outer finisher with expected manifest"]
```

To verify **group completeness**, check `expectedKeys` or manifests in an outer finisher or reconciliation step. Checking `sum,count,average` inside a single group belongs in the inner finisher.

### Map Copy Is Not a Deep Freeze

`Map.copyOf(map)` freezes map structure without freezing mutable values such as `List<MutableOrder>` or `MutableSummary`. When a deep snapshot is required, finalize **every value** first, then freeze the **outer map**.

## 10. `partitioningBy` and Empty Branches

`partitioningBy(predicate,downstream)` creates both Boolean branches in the result even when one branch has zero elements.

```java
Map<Boolean, List<Integer>> result =
    Stream.of(2, 4, 6)
        .collect(Collectors.partitioningBy(
            n -> n % 2 == 0,
            Collectors.collectingAndThen(
                Collectors.toList(), List::copyOf
            )
        ));
// true=[2,4,6], false=[].
```

Using `maxBy` + `Optional::orElseThrow` inside `partitioningBy` causes the empty branch's finisher to throw. That makes sense only if the business contract forbids empty branches. Key distinction: **`groupingBy` creates no group for absent keys, whereas `partitioningBy` creates both branches**.

## 11. Finalizing `Optional` After `maxBy`

```java
String biggestId = orders.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.maxBy(
            Comparator.comparing(Order::amount)
        ),
        max -> max.map(Order::orderId)
            .orElse("NONE")
    ));
```

`maxBy` produces `Optional<Order>`; the finisher converts it to `String` per empty policy. If an empty stream is meaningful, return `Optional<String>` or a typed result with a reason. If a winner is always mandatory, `orElseThrow` is fine provided empty inputs are tested.

When two orders tie on amount, comparing only by amount yields non-deterministic winners. Add an ID/revision tie-breaker:

```java
Comparator<Order> ranking =
    Comparator.comparing(Order::amount)
        .thenComparing(Order::orderId);
```

With this comparator, `maxBy` chooses the larger ID on ties. If business logic wants the smaller ID on ties, adjust the comparator accordingly.

## 12. Count and Sum, Then Average in the Finisher

Exact averaging must keep `(sum,count)` instead of taking the unweighted mean of worker averages:

```text
worker A: count=100, sum=1000, avg=10
worker B: count=1,   sum=100,  avg=100
```

\[
\operatorname{avg}=\frac{1000+100}{100+1}
=\frac{1100}{101}\approx 10.89.
\]

Averaging the averages `(10+100)/2=55` is wrong.

```java
record Summary(long count, BigDecimal sum, BigDecimal avg) {}

static final class Acc {
    long count;
    BigDecimal sum = new BigDecimal("0.00");

    void add(BigDecimal amount) {
        count = Math.addExact(count, 1L);
        sum = sum.add(amount);
    }

    Acc combine(Acc other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Summary freeze() {
        if (count == 0) {
            throw new IllegalStateException("Empty group");
        }
        return new Summary(
            count, sum,
            sum.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP
            )
        );
    }
}
```

This snippet requires importing `BigDecimal` and `RoundingMode` inside a class. Scale 2 and `HALF_UP` illustrate the policy; real financial systems need pinned rounding/precision rules and currency versions.

```java
Collector<BigDecimal, ?, Summary> collector =
    Collectors.collectingAndThen(
        Collector.of(
            Acc::new,
            Acc::add,
            Acc::combine
        ),
        Acc::freeze
    );
```

Three-argument `Collector.of` has identity finish on the accumulator; `collectingAndThen` produces `Summary` with the new finisher. On empty inputs, `freeze` above throws per policy; return an empty summary or `Optional` if emptiness is valid.

## 13. Java 17: Full Aggregation, Finisher, and Reconciliation Example

This standalone example needs no DB or broker: **5 customer reference rows** (with one identical duplicate `c1/RETAIL`) become **4 unique customers**; **11 order rows** include one replay `o02`, one `CANCELLED`, and one `PAID` referencing missing customer `c9`, leaving **8 accepted orders** across **4 groups** keyed by `(region,currency,segment)`.

One collector uses `MutableSummary` and a finisher to emit `Summary(count,sum,average)`; another uses `mapping` to sort and freeze each group's order ID list; an outer finisher freezes the entire Map. Invariants are verified against `Collectors.counting()` and per-currency totals.

**Limitation:** the program runs a single batch in RAM. It does not prove durability or exactly-once behavior across crashes. Later sections cover sinks, transactions, and checkpoints separately.

Save as `CollectingAndThenDemo.java` and run on Java 17+.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectingAndThenDemo {
    record Customer(String customerId, String segment) {
        Customer {
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            segment = Objects.requireNonNull(
                segment, "segment").strip()
                .toUpperCase(Locale.ROOT);
            if (!customerId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("RETAIL", "VIP").contains(segment)) {
                throw new IllegalArgumentException(
                    "Invalid customer");
            }
        }
    }

    record Order(
        String orderId,
        String customerId,
        String region,
        String currency,
        BigDecimal amount,
        String status
    ) {
        Order {
            orderId = Objects.requireNonNull(
                orderId, "orderId").strip();
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            status = Objects.requireNonNull(
                status, "status").strip()
                .toUpperCase(Locale.ROOT);
            if (!orderId.matches("[a-z0-9-]{1,32}")
                    || !customerId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("HCM", "HN").contains(region)
                    || !Set.of("VND", "USD").contains(currency)
                    || amount.signum() < 0
                    || !Set.of("PAID", "CANCELLED")
                        .contains(status)) {
                throw new IllegalArgumentException(
                    "Invalid order");
            }
        }
    }

    record GroupKey(
        String region, String currency, String segment
    ) {}

    record Enriched(Order order, Customer customer) {
        GroupKey key() {
            return new GroupKey(
                order.region(),
                order.currency(),
                customer.segment()
            );
        }
    }

    record Summary(
        long count, BigDecimal sum, BigDecimal average
    ) {
        Summary {
            if (count < 1) {
                throw new IllegalArgumentException(
                    "Summary needs nonempty group");
            }
            Objects.requireNonNull(sum, "sum");
            Objects.requireNonNull(average, "average");
        }
    }

    static final class MutableSummary {
        private long count;
        private BigDecimal sum = new BigDecimal("0.00");

        void add(Enriched row) {
            count = Math.addExact(count, 1L);
            sum = sum.add(row.order().amount());
        }

        MutableSummary combine(MutableSummary other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }

        Summary freeze() {
            if (count == 0) {
                throw new IllegalStateException(
                    "Empty group cannot create Summary");
            }
            BigDecimal average = sum.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP
            );
            return new Summary(count, sum, average);
        }
    }

    record ReferenceIndex(
        Map<String, Customer> byId,
        int duplicateEquivalent
    ) {}

    static ReferenceIndex buildIndex(
        List<Customer> referenceRows
    ) {
        Map<String, Customer> byId = new HashMap<>();
        int duplicates = 0;
        for (Customer customer : referenceRows) {
            Customer previous = byId.putIfAbsent(
                customer.customerId(), customer);
            if (previous != null) {
                if (!previous.equals(customer)) {
                    throw new IllegalStateException(
                        "Conflicting reference: "
                        + customer.customerId());
                }
                duplicates++;
            }
        }
        return new ReferenceIndex(
            Map.copyOf(byId), duplicates);
    }

    static Order order(
        String id, String customerId, String region,
        String currency, String amount, String status
    ) {
        return new Order(
            id, customerId, region, currency,
            new BigDecimal(amount), status);
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void expectUnsupported(
        Runnable action, String message
    ) {
        try {
            action.run();
        } catch (UnsupportedOperationException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Customer> referenceRows = List.of(
            new Customer("c1", "RETAIL"),
            new Customer("c2", "VIP"),
            new Customer("c3", "RETAIL"),
            new Customer("c4", "VIP"),
            new Customer("c1", "RETAIL")
        );
        ReferenceIndex reference =
            buildIndex(referenceRows);
        check(referenceRows.size() == 5
                && reference.byId().size() == 4
                && reference.duplicateEquivalent() == 1,
            "Reference index mismatch");

        List<Order> input = List.of(
            order("o01", "c1", "HCM", "VND",
                "100.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID"),
            order("o03", "c1", " hcm ", "VND",
                "50.00", "PAID"),
            order("o04", "c3", "HN", "VND",
                "70.00", "PAID"),
            order("o05", "c4", "HCM", "USD",
                "10.00", "PAID"),
            order("o06", "c2", "HCM", "VND",
                "20.00", "CANCELLED"),
            order("o07", "c9", "HCM", "VND",
                "30.00", "PAID"),
            order("o08", "c2", "HCM", "VND",
                "80.00", "PAID"),
            order("o09", "c3", "HN", "VND",
                "20.00", "PAID"),
            order("o10", "c4", "HCM", "USD",
                "5.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID")
        );

        // Classify inputs first, then run collectingAndThen.
        Map<String, Order> seen = new HashMap<>();
        List<Enriched> accepted = new ArrayList<>();
        int replay = 0;
        int rejected = 0;
        int missingReference = 0;

        for (Order order : input) {
            Order old = seen.putIfAbsent(
                order.orderId(), order);
            if (old != null) {
                if (!old.equals(order)) {
                    throw new IllegalStateException(
                        "Conflicting order ID: "
                        + order.orderId());
                }
                replay++;
                continue;
            }

            if (order.status().equals("CANCELLED")) {
                rejected++;
                continue;
            }

            Customer customer =
                reference.byId().get(order.customerId());
            if (customer == null) {
                missingReference++;
                continue;
            }

            accepted.add(new Enriched(order, customer));
        }

        check(input.size() == 11
                && seen.size() == 10
                && replay == 1
                && rejected == 1
                && missingReference == 1
                && accepted.size() == 8,
            "Input classification mismatch");

        // Mutable accumulator, immutable Summary result.
        Collector<Enriched, ?, Summary> summaryCollector =
            Collectors.collectingAndThen(
                Collector.of(
                    MutableSummary::new,
                    MutableSummary::add,
                    MutableSummary::combine
                ),
                MutableSummary::freeze
            );

        // Inner finisher per group, outer finisher on the map.
        Map<GroupKey, Summary> summaries =
            accepted.stream().collect(
                Collectors.collectingAndThen(
                    Collectors.groupingBy(
                        Enriched::key, summaryCollector
                    ),
                    Map::copyOf
                )
            );
        check(summaries.size() == 4, "Wrong group count");

        // Map Order -> ID, sort and freeze per group.
        Collector<Enriched, ?, List<String>> idsCollector =
            Collectors.collectingAndThen(
                Collectors.mapping(
                    (Enriched row) ->
                        row.order().orderId(),
                    Collectors.toCollection(ArrayList::new)
                ),
                ids -> {
                    ids.sort(Comparator.naturalOrder());
                    return List.copyOf(ids);
                }
            );

        Map<GroupKey, List<String>> idsByGroup =
            accepted.stream().collect(
                Collectors.collectingAndThen(
                    Collectors.groupingBy(
                        Enriched::key, idsCollector
                    ),
                    Map::copyOf
                )
            );
        check(idsByGroup.size() == 4
                && idsByGroup.get(
                    new GroupKey("HCM", "VND", "VIP")
                ).equals(List.of("o02", "o08")),
            "Sorted IDs mismatch");

        expectUnsupported(
            () -> summaries.clear(),
            "Outer Map must reject mutation");
        expectUnsupported(
            () -> idsByGroup.get(
                new GroupKey("HCM", "VND", "VIP")
            ).add("o99"),
            "Inner List must reject mutation");

        // Independent count oracle using groupingBy/counting.
        Map<GroupKey, Long> countOracle =
            accepted.stream()
                .collect(Collectors.groupingBy(
                    Enriched::key, Collectors.counting()
                ));

        long counted = 0L;
        Map<String, BigDecimal> moneyByCurrency =
            new HashMap<>();

        for (var entry : summaries.entrySet()) {
            GroupKey key = entry.getKey();
            Summary summary = entry.getValue();
            check(Objects.equals(
                    countOracle.get(key), summary.count()),
                "Map and count oracle disagree");
            counted = Math.addExact(counted, summary.count());
            moneyByCurrency.merge(
                key.currency(),
                summary.sum(),
                BigDecimal::add
            );
        }

        check(counted == accepted.size(),
            "Lost or duplicated group contributions");
        check(moneyByCurrency.get("VND").compareTo(
                new BigDecimal("520.00")) == 0
                && moneyByCurrency.get("USD").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Currency totals disagree");

        // GLOBAL finisher, sorts all N before slicing top-3.
        List<String> top3 =
            accepted.stream().collect(
                Collectors.collectingAndThen(
                    Collectors.toCollection(ArrayList::new),
                    rows -> {
                        rows.sort(
                            Comparator.comparing(
                                (Enriched row) ->
                                    row.order().amount()
                            ).reversed()
                            .thenComparing(
                                row -> row.order().orderId()
                            )
                        );
                        return rows.stream()
                            .limit(3)
                            .map(row -> row.order().orderId())
                            .toList();
                    }
                )
            );
        check(top3.equals(List.of("o02", "o01", "o08")),
            "Wrong top3");

        // Finisher handles Optional when collection is empty.
        String largest = accepted.stream()
            .collect(Collectors.collectingAndThen(
                Collectors.maxBy(
                    Comparator.comparing(
                        (Enriched row) -> row.order().amount()
                    )
                ),
                maybe -> maybe
                    .map(row -> row.order().orderId())
                    .orElse("NONE")
            ));
        check(largest.equals("o02"), "Wrong largest");

        List<GroupKey> orderedKeys =
            new ArrayList<>(summaries.keySet());
        orderedKeys.sort(
            Comparator.comparing(GroupKey::region)
                .thenComparing(GroupKey::currency)
                .thenComparing(GroupKey::segment)
        );

        System.out.println(
            "References=5 unique=4 duplicateEquivalent=1");
        System.out.println(
            "Input=11 unique=10 replay=1 rejected=1 missing=1");
        System.out.println("Accepted=8 groups=4");

        for (GroupKey key : orderedKeys) {
            Summary s = summaries.get(key);
            System.out.println(
                key.region() + "/" + key.currency()
                + "/" + key.segment()
                + " count=" + s.count()
                + " sum=" + s.sum()
                + " avg=" + s.average()
                + " ids=" + idsByGroup.get(key)
            );
        }

        System.out.println("VND=520.00 USD=15.00");
        System.out.println(
            "Top3=" + top3 + " largest=" + largest);
        System.out.println(
            "Immutable nested output: PASS");
        System.out.println(
            "Collectors counting reconciliation: PASS");
        System.out.println("Validation: PASS");
    }
}
```

Expected output:

```text
References=5 unique=4 duplicateEquivalent=1
Input=11 unique=10 replay=1 rejected=1 missing=1
Accepted=8 groups=4
HCM/USD/VIP count=2 sum=15.00 avg=7.50 ids=[o05, o10]
HCM/VND/RETAIL count=2 sum=150.00 avg=75.00 ids=[o01, o03]
HCM/VND/VIP count=2 sum=280.00 avg=140.00 ids=[o02, o08]
HN/VND/RETAIL count=2 sum=90.00 avg=45.00 ids=[o04, o09]
VND=520.00 USD=15.00
Top3=[o02, o01, o08] largest=o02
Immutable nested output: PASS
Collectors counting reconciliation: PASS
Validation: PASS
```

### 13.1. Scope of Finishers in the Demo

- `summaryCollector` builds one `Summary` after all `Enriched` items for **one group** are accumulated and combined.
- `idsCollector` builds one sorted, unmodifiable `List<String>` **per group**.
- Outer finisher `Map::copyOf` receives the **complete Map**, not per element.
- The top-3 collector sorts **all eight accepted records**, so it does not save memory like a heap.
- `maxBy` produces `Optional<Enriched>`, and its finisher converts it to an ID or `"NONE"` per policy.

### 13.2. Why Does the Demo Still Need Dedup Before the Collector?

If replayed order `o02` enters the collector twice, the finisher still executes properly **technically**, yet revenue increases by an extra 200 VND. Deduplication must be solved by logical ID and conflict policy **before aggregating**, even when the source sends identical copies.

### 13.3. Why Is the Map Not Printed Directly?

`Map.copyOf` does not guarantee key order. The code creates `orderedKeys` and sorts by `region/currency/segment` for reproducible output. When sources are unordered or parallel, never use random order to resolve revisions or pick winners.

### 13.4. Why Are Monetary Totals Split into Two Units?

The eight accepted orders total:

\[
\mathrm{VND}=150+280+90=520,\qquad
\mathrm{USD}=15.
\]

Never combine `520 VND` and `15 USD` into "535 money" lacking currency. Averages are computed **within each group** from count and sum, never by averaging group averages equally.

### 13.5. Does the Demo Guarantee Durable Output?

No. `Map.copyOf` and `Summary` live only in RAM. If the process dies before sink commit, in-RAM results vanish. If the source ACKs before commit, replay may fail to recover everything. Publication must be designed separately.

## 14. When to Use collectingAndThen vs. When Not To

Do not make `collectingAndThen` your default for every terminal operation.

| Goal | Often Clearer Alternative |
| --- | --- |
| Simply want an unmodifiable list, Java 17 allows null | `Stream.toList()` |
| Want an unmodifiable list rejecting null | `Collectors.toUnmodifiableList()` |
| Want a mutable `ArrayList` | `Collectors.toCollection(ArrayList::new)` |
| Need sort and freeze after collect | `collectingAndThen(toCollection(...),sortAndCopy)` |
| Only need per-key counts | `groupingBy(key,counting())` |
| Only need per-key sums | `groupingBy(key,reducing(...))` |
| Need final count/sum/average DTO | `(count,sum)` accumulator + finisher |
| Need unmodifiable result map | `collectingAndThen(groupingBy(...),Map::copyOf)` |
| Need max with empty policy | `collectingAndThen(maxBy(...),resolveOptional)` |
| Need top-T from huge N | Bounded heap instead of full-sort N inside finisher |
| Need per-record error isolation | Typed validation prior to `collect` |
| Need file/DB writes and source ACK | Dedicated sink/checkpoint protocol |
| Need keyed state across multiple batches | State store/streaming engine, not just a collector |

A finisher is most valuable when the **collected result needs a meaningful final transformation**: freezing, validating, computing a group-wide metric, attaching metadata, or changing result types. Pure per-element transformations belong in intermediate `map` stages.

### `Collectors.teeing` Is Another Option

On Java 12+, `Collectors.teeing(downstream1,downstream2,merger)` gathers two quantities and merges them, e.g., count and sum. If `merger` already returns the desired final DTO, there is no need to wrap it in `collectingAndThen`. Pick whichever yields clearer, more testable code.

```java
record CountAndSum(long count, BigDecimal sum) {}

CountAndSum result = amounts.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.reducing(
            BigDecimal.ZERO,
            BigDecimal::add
        ),
        CountAndSum::new
    ));
```

This snippet is contextual; `amounts` is an appropriate `Stream/Collection<BigDecimal>` with required imports. If you need post-check validation on count/sum and then compute an average, `collectingAndThen(teeing(...),finishSummary)` works, though avoid redundant wrappers.

## 15. Null, Empty, Order, and Ownership

### Null Policy Can Change at the Finisher

```java
List<String> withNull =
    Stream.<String>of("HCM", null, "HN")
        .collect(Collectors.collectingAndThen(
            Collectors.toCollection(ArrayList::new),
            List::copyOf
        ));
// List.copyOf throws NullPointerException.
```

The `ArrayList` accumulator accepts null, whereas finisher `List.copyOf` rejects it. **That is `List.copyOf`'s behavior, not a complete data-quality check.** If `region` is mandatory, validate before grouping with explicit reasons and source positions instead of letting bad records cause vague NPEs at the end of a job.

### Empty Scope Can Be Valid

```java
List<String> empty = Stream.<String>empty()
    .collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf
    ));
// []
```

By contrast, `collectingAndThen(maxBy(...),Optional::orElseThrow)` throws when empty. Distinguish a **genuinely empty source snapshot** from a **failed source read yielding zero events**. Both produce empty lists in RAM, yet carry opposite business meanings.

### Ordering

`List.copyOf` preserves the input list's encounter order. `Map.copyOf` **does not guarantee** iteration order. `groupingBy` may use a map without deterministic order per contract. For ordered reports, sort entries/rows with a tie-breaking comparator.

### Ownership

Never return a direct reference to a mutable accumulator to another consumer while pretending it is frozen. Across threads, pass immutable DTOs, defensive copies, and valid publication/happens-before mechanisms. `Map.copyOf` does not provide memory barriers for concurrently mutated inner objects.

## 16. Parallel Streams and Side-Effecting Finishers

In `parallelStream`, the framework may create many accumulators, invoke combiners, and then run the finisher on the final combined accumulation result of each collector scope. **How often `supplier` and `combiner` run is unspecified**; assuming they run once is dangerous.

### Requirements on Accumulator and Combiner

- Supplier returns fresh state—never a `static MutableSummary` shared across tasks.
- Accumulator updates only its assigned state; never mutates the traversed source.
- Combiner merges two partials using an associative operation with a valid identity.
- Never place external side effects inside `combiner` or `finisher`.
- Finisher produces deterministic results without relying on clocks, randomness, or unguaranteed ordering.
- Never declare `CONCURRENT` when state is not thread-safe.

```java
// ANTI-PATTERN: side effect lacking retries/idempotency.
List<ReportRow> rows = stream.collect(
    Collectors.collectingAndThen(
        Collectors.toList(),
        list -> {
            webhookClient.send(list);
            return list;
        }
    )
);
```

This is an illustrative snippet. If the webhook receives the payload yet the response drops, the collector may throw even though the effect occurred. Rerunning the job sends duplicates. **Isolate notifications into a durable outbox/worker**, keeping finishers pure and easily testable.

### Parallelism Does Not Automatically Fix Floating-Point Arithmetic

`BigDecimal.add` handles exact decimals of the same currency under consistent rules. `double` introduces merge-tree-dependent rounding differences. Compute averages from `sum/count`, not rounded partial averages. Corrections/retractions require state/version protocols outside the collector.

## 17. Batch: Finalize First, Then Stage and Commit

A finite batch can use collectors to produce per-chunk snapshots:

```mermaid
flowchart TD
    I["Input snapshot/manifest"] --> P["Parse, normalize, validate"]
    P --> D["Dedup, lookup reference"]
    D --> C["Collect grouping/summaries"]
    C --> F["collectingAndThen: validate/freeze DTO"]
    F --> G{"Count, amount, identity, version PASS?"}
    G -->|No| Q["Quarantine / fail scope"]
    G -->|Yes| S["Stage output parts"]
    S --> K["Commit sink / manifest version"]
    K --> O["PUBLISHED"]
```

**A finisher is not a transaction.** If the JVM dies after `collectingAndThen` returns but before `sink.commit`, the in-RAM output is lost. If the source was ACKed early, events may not replay. Persist state/decisions and ACK according to proper sink/source protocols.

### Atomic Publication May Require a Manifest

If a report consists of 20 output parts, consumers must not scan staging and read 19 parts as final. Use a final manifest or transaction marker once all parts and checksums pass validation. One chunk's finisher succeeding does not prove the entire batch is published.

### Memory Limits

If each group holds millions of IDs to sort and freeze, the finisher can become a huge heap spike. Options include:

- Chunking and spilling partials to disk.
- Pre-aggregating `(count,sum)` instead of retaining full Lists when only numbers are needed.
- External sort/merge when ordered output is required.
- Bounded heaps for small top-K.
- Quotas on `group_key_count`, bytes, and oldest pending range.
- Explicit backpressure/rejection when RAM/disk budgets are exceeded.

## 18. Streaming: Finishers Do Not Manage Watermarks

A continuous streaming pipeline has no global end. You cannot run `collectingAndThen(toList(),...)` over an unbounded source expecting a finite list.

Bound the scope: **micro-batches**, **checkpoint epochs**, or **triggered event-time windows**.

```text
(source, partition, offset)
 → normalize/validate
 → dedup by event ID/revision
 → keyBy(region,currency,window)
 → update keyed count/sum state
 → trigger by watermark
 → finalize snapshot version vN
 → sink upsert / checkpoint
```

### On-Time Windows Are Not Always Final Historical Results

Window `[10:00,10:05)` emits total `100`; later a valid late event brings the total to `120`. You can finalize snapshot `v1=100` then `v2=120`, provided the sink **upserts version 2** or applies a `+20` delta once. If downstream sums both snapshots, it gets `220`—wrong.

A micro-batch finisher knows nothing about watermarks, allowed lateness, TTL, replay horizons, or output versions. Those belong to keyed/window state and source/sink protocols. Never use `takeWhile(eventTime<cutoff)` as a watermark when events arrive out of order.

### Checkpoints Cannot Rely on `List.size()`

Even when a finisher returns N records in RAM, earlier offsets may remain uncommitted durably. Never advance source ACKs past unresolved gaps; keep identities and durable/transactional decisions so replays never duplicate outputs.

## 19. Distributed Processing: Merge Partials Before Finalization

In multi-worker systems:

```text
Worker A -> (HCM,VND,count=2,sum=150)
Worker B -> (HCM,VND,count=3,sum=300)
Global   -> (HCM,VND,count=5,sum=450)
Finisher -> Summary(count=5,sum=450,avg=90)
```

If local finishers kept only `avg` and discarded count/sum, the global stage cannot compute the right average. Keeping `count,sum` locally allows merging globally and finishing once at the end.

**Associativity/commutativity does not equal idempotency.** If Worker A retries and resends its partial, global totals double-count unless partials carry logical identity. Use `(jobId,sourcePartition,range,epoch,ruleVersion)`, checkpoints, and owner fencing or transactions.

`parallelStream` inside one JVM provides neither network shuffling, distributed checkpoints, nor exactly-once semantics. Never call `Map.copyOf` or an immutable `Summary` proof against cluster-wide replay.

## 20. Failures and Recovery at Each Boundary

| Failure Point | Example | Safe Decision |
| --- | --- | --- |
| Parse | Unparseable amount | `FAILED_DATA` / quarantine per contract |
| Normalize | Invalid region | Explicit reason, no fabricated defaults |
| Reference lookup | DB timeout | Retry within budget; do not treat as missing |
| Index | Same ID with differing reference payload | Conflict / versioned resolver |
| Accumulator | Count overflow / broken invariant | Fail scope; never emit fake summary |
| Combiner | Same partial merged twice | Detect double counting / enforce idempotency |
| Finisher | `List.copyOf` encounters null | Per-record validation upstream to pinpoint record |
| Finisher | Average with `count=0` | Explicit empty policy |
| Finisher | Totals mismatch | Block publication and reconcile |
| Sink | Write error before commit | Bounded retry, preserve progress |
| Sink | Commit succeeded, response lost | `COMMIT_UNKNOWN` / reconcile / idempotent retry |
| Source ACK | ACK before sink commit | Risk of losing contributions on crash |
| Remote webhook | Timeout after send | Outbox/retry with operation ID |
| Worker rebalance | Stale attempt still sends partial | Fencing / owner epoch |

Never catch all collector exceptions and return `List.of()` when an empty result is also a valid business outcome. Doing so masks errors and makes incomplete reports look successful.

## 21. Complexity in Terms of N, K, D, and T

Let:

- `N`: accepted input records in a finite scope.
- `K`: number of group keys.
- `N_g`: elements in group `g`.
- `D`: distinct IDs tracked for uniqueness/dedup.
- `T`: top-T elements selected.
- `P`: partial accumulators created during parallel reduction.
- `B`: actual bytes of results/payloads retained in memory.

| Collector / Finisher | Typical Time | Auxiliary Memory |
| --- | --- | --- |
| `counting()` formatted in finisher | O(N), finish O(1) | O(1) |
| `toList()` then `List.copyOf` | O(N) collect + O(N) structural copy when needed | O(N) |
| `toCollection(ArrayList::new)` then sort/copy | O(N log N) sort | O(N) |
| `groupingBy(key,counting())` | Expected O(N) hash grouping | O(K) |
| `groupingBy(key,summaryCollector)` | Expected O(N) for small per-key summaries | O(K) |
| Group lists then sort each group | O(N + ΣN_g log N_g) | Up to O(N) |
| Outer finisher `Map.copyOf` | Additional O(K) for structure | O(K) |
| `maxBy` then resolve Optional | O(N) | O(1) accumulator |
| Finisher checking uniqueness via `HashSet` | Expected O(N) | O(D) beyond list |
| Heap top-T | O(N log T) | O(T), unlike full sort |

These Big-O bounds assume reasonable hash/comparator costs and are not latency SLAs. When `K≈N`, grouping barely reduces row counts. When a hot group holds millions of IDs, sorting and copying that single group creates large heap/GC spikes.

### Concise Code Is Not Necessarily Cheap

```java
List<Order> result = orders.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        list -> {
            list.sort(orderComparator);
            return List.copyOf(list);
        }
    ));
```

Few lines of code, yet it still retains and sorts all N elements. If only revenue is needed, use a compact per-key aggregating collector; if only top-10 is needed, use a bounded heap/partial selection.

### Meaningful Benchmarks

Measure **after the terminal operation actually finishes** over the same snapshot, same Java 17/JVM, after warm-up, verifying outputs against an oracle. Track p95/p99 latency, allocations, GC pauses, peak heap, throughput, materialized output size, and committed business contributions. Never benchmark lazy pipeline construction alone and call it processing time.

## 22. Observability: Finisher Completion Does Not Equal Published

| Metric | Meaning |
| --- | --- |
| `raw_input_total` | Source records in range/epoch |
| `accepted_contributions_total` | Logical accepted events after filter/dedup |
| `duplicate_replay_total` | Duplicate raw records creating no new business effect |
| `duplicate_conflict_total` | Same identity with differing payload/version |
| `reference_missing_total` | Unmatched keys against complete reference snapshot |
| `reference_lookup_error_total` | Infrastructure lookup failures |
| `collector_groups` | Group key count K |
| `collector_accumulator_bytes` | Accumulation state memory |
| `collector_finisher_duration_seconds` | Finalization cost |
| `collector_result_bytes` | Post-finisher data size |
| `group_size_p99` | Hot keys with expensive per-group sort/copy |
| `collector_validation_failures_total{reason}` | Finisher failure breakdown |
| `sum_group_counts_gap` | Discrepancy between ΣgroupCount and accepted contributions |
| `amount_gap_by_currency` | Pre/post-aggregation monetary difference |
| `parallel_combine_total` | Merge count when instrumented |
| `sink_committed_unique_total` | Durably written logical contributions |
| `source_checkpoint_lag` | Un-ACKed source progress |
| `outbox_pending_total` | Remaining notification obligations |
| `watermark_lag_seconds` | Streaming event-time progress |
| `manifest_publish_status` | `STAGED`/`VALIDATED`/`PUBLISHED` |

A `groupingBy` with K groups finalizes K summaries; hence **finisher invocations do not equal input record count**. Meanwhile, a finisher can finish before the sink commits. Never treat a `collector_finished` metric as proof of publication.

Never use individual `orderId` or `eventId` values as high-cardinality time-series labels; store detailed IDs in logs/traces/audits with proper retention and access controls.

## 23. Test Matrix and Fault Injection

| Test | Setup | Expected Contract |
| --- | --- | --- |
| Empty stream + `List.copyOf` | Zero elements | Empty unmodifiable result |
| `counting()` + finisher | Empty input | `0`, no unexpected error |
| `maxBy` + fallback | Empty input | Optional resolved per policy |
| Empty `false` partition | All elements `true` | Does not throw unexpectedly |
| Missing group key | Expected key absent in input | Outer validation catches missing group |
| Classifier returns null | Missing region | Data validation catches before collect |
| List containing null | `List.copyOf` finisher | NPE; caught cleanly upstream via validation |
| Single group | N items sharing key | `count=N`, accurate sum |
| N groups | Unique key per item | `K=N`, resources measured |
| Mutable working accumulator | N elements | Immutable final DTO |
| `List.copyOf` output | Attempt `add/set` | `UnsupportedOperationException` |
| Unmodifiable outer map | Attempt `put/clear` | `UnsupportedOperationException` |
| Unmodifiable nested list | Attempt `add` on group list | `UnsupportedOperationException` |
| Mutable element | Mutate original object | Shallow immutability identified |
| Map iteration order | Hashed input | No reliance on unsorted key order |
| Sort tie-break | Equal amounts | Deterministic rank per comparator |
| Partial accumulator combine | Disjoint partials | `count/sum` merge accurately |
| Average from partials | Disparate counts | `sum/count`, not avg-of-avgs |
| Parallel stream | Large N, many groups | Semantically identical to sequential |
| Side-effecting finisher | Job retry | Test exposes duplication risk; redesigned |
| Exact duplicate event | Replay same ID/payload | Single business contribution |
| Conflicting duplicate event | Same ID, different amount | FAIL or versioned resolver |
| Reference duplicate | `c1/RETAIL` repeated | Index keeps one, duplicate metric increments |
| Reference conflict | `c1/RETAIL` and `c1/VIP` | Caught rather than blindly overwritten |
| Missing lookup | Customer `c9` absent | Unmatched per policy |
| Reference timeout | DB failure loading snapshot | Not treated as missing |
| Cross-currency | USD and VND in same region | Totals separated by currency |
| One-to-many join | One order matches three rows | Fanout counted properly without inflating revenue |
| Snapshot v1/v2 | Late correction | Upsert/retraction, never sums two snapshots |
| Checkpoint mismatch | Source ACK ahead of durable sink | Data-loss risk caught |
| Crash after sink commit | Source ACK lost | Replay is idempotent |
| Stale worker | Worker A sends partial post-rebalance | Fencing rejects stale write |
| Empty source due to error | Connection fails | Empty batch not marked succeeded |
| Quota exceeded | Giant hot group | Backpressure/spill/explicit failure |
| Characteristic check | Wrap `IDENTITY_FINISH` collector | Wrapper strips `IDENTITY_FINISH` |

### Count Invariant of the Example

With 11 raw orders:

\[
11=8_{\mathrm{accepted}}+1_{\mathrm{rejected}}
+1_{\mathrm{missingRef}}+1_{\mathrm{replay}}.
\]

When each accepted order contributes **once to one group**:

\[
\sum_{g\in G}\mathrm{count}(g)=8.
\]

With `flatMap`, one-to-many joins, or sliding windows, the right-hand side must be **post-fanout contributions**, not necessarily raw input count.

### Monetary Invariant

\[
\sum_{g:\,\mathrm{currency}(g)=\mathrm{VND}}
\mathrm{sum}(g)=520.00,
\qquad
\sum_{g:\,\mathrm{currency}(g)=\mathrm{USD}}
\mathrm{sum}(g)=15.00.
\]

Never combine currencies without an explicit conversion policy. When corrections exist, retract/replace old contributions by revision and event time prior to reconciliation.

### Source/Sink Invariant

On a partitioned source, checkpoints must never advance past logical records lacking durable effects/decisions per contract. A finalized in-RAM collector result does not replace transaction/manifest proof; replaying the same logical identity must never duplicate committed outputs.

## 24. Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating finisher like per-record `map` | Wrong scope/cost | Finisher receives downstream result |
| Assuming inner grouping finisher runs once globally | Validation placed at wrong level | Inner is per-group, outer is per-map |
| Assuming finisher runs per parallel partial | Wrong counting logic | Respect reduction lifecycle |
| Ignoring the combiner | Wrong parallel count/sum | Associative merge with valid identity |
| Keeping `IDENTITY_FINISH` on wrapped collector | Misunderstands contract | Recognize stripped characteristic |
| Using static mutable accumulator | Cross-run/thread state corruption | Fresh supplier / strict ownership |
| Calling HTTP/DB inside finisher | Retries duplicate, unknown commits | Separate sink/outbox/transaction |
| `List.copyOf` on unvalidated nulls | Late NPE without reason | Validate per record upfront |
| Using `Map.copyOf` expecting deep freeze | Mutable elements still change | Immutable DTOs / defensive copies |
| Relying on Map iteration order | Non-reproducible CSVs | Sort entries with tie-breakers |
| Sorting all N for top-3 | Excessive RAM/time | Bounded heap / partial selection |
| Averaging local averages | Wrong when group sizes differ | Keep `sum/count` then divide |
| Using `maxBy` `orElseThrow` when empty is valid | Spurious failures | `Optional` / typed empty state |
| Expecting missing groups to trigger finisher | Missing groups go undetected | Expected set / outer validation |
| Mixing currencies in one key | Meaningless totals | Composite key with currency |
| Retaining raw List when only count is needed | OOM | `count/sum` downstream collectors |
| Catching all errors and returning empty List | Masks failures | Fail / emit typed decisions explicitly |
| Treating local distinct as global | Cross-partition duplicates | Durable global key state |
| Retrying partials and adding again | Double-counted revenue | Logical partial ID / idempotency |
| Treating in-RAM final DTO as published | Crash loses result | Stage/commit/manifest |
| Closing window right on first on-time fire | Drops late corrections | Watermarks / allowed lateness / versions |

## 25. Practice Exercises

A Java 17 `DATA_PROCESSING` system receives order events from 8 partitions. Each record contains:

```text
tenantId, orderId, revision, customerId, status,
region, currency, amount, eventTime,
sourcePartition, sourceOffset
```

The customer reference table has `(tenantId,customerId,segment,validFrom,referenceVersion)`. The pipeline normalizes → validates → deduplicates/resolves revisions → joins reference → groups by `(tenant,region,currency,5-minute-window)` → computes count/sum/average → validates/publishes. Some outputs require sorted ID lists; final numbers require unmodifiable DTOs and snapshot metadata.

Complete the following:

1. Write the generic signature of `collectingAndThen`, explaining `T,A,R,RR` and when the finisher runs.
2. Draw the `supplier/accumulator/combiner/finisher` flow for sequential and parallel execution.
3. Write a collector gathering IDs into `ArrayList`, sorting, and calling `List.copyOf`; test that `add` fails.
4. Compare that collector with `Stream.toList` and `toUnmodifiableList`, including null policies.
5. Wrap `counting()` with a finisher returning an immutable `Metric(name,value)`.
6. Write `groupingBy(region, collectingAndThen(mapping(orderId,toCollection(...)),sortAndCopy))`.
7. Wrap `groupingBy` with `Map::copyOf`; test that both the map and value lists reject mutation.
8. Explain why `Map.copyOf` does not ensure a deeply immutable snapshot when values are mutable.
9. Design a `(count,sum)` accumulator and an average finisher with `BigDecimal`/rounding policy.
10. Given two partials of different sizes, prove average-of-averages is wrong.
11. Write a `maxBy` finisher handling empty streams and ID tie-breaking.
12. Compare `groupingBy` missing-key behavior against `partitioningBy` empty-branch behavior.
13. Create a `Report` record containing source snapshot ID, rule version, groups, and accepted count; validate the full report in an outer finisher.
14. Select top-10 via a full-sort finisher vs. a bounded heap; analyze O(N log N) vs. O(N log 10).
15. Compare sequential and parallel outputs on the same snapshot without relying on task completion order.
16. Inspect the `IDENTITY_FINISH` characteristic of `Collector.of` before and after wrapping.
17. Distinguish work suitable for a finisher (sort/validate/freeze) from work that does not belong there (HTTP/DB/ACK).
18. Inject `null` into the input and explain why an error reason must be captured before the finisher.
19. Design a policy when a hot group accumulates millions of IDs: quotas, spill, partial aggregation, backpressure.
20. Split input across four workers; define logical partial IDs and explain how to stop double counting on retry.
21. Design an event-time window with late corrections v1/v2 where the sink uses upserts/retractions.
22. Reconcile `raw → duplicate/rejected/missing → accepted → per-currency group contributions`.
23. Design fault injection at the finisher, unknown sink commit, checkpoint, and rebalance boundaries.
24. Propose dashboard metrics for group count, finisher duration, peak heap, oldest gap, amount mismatch, replays, and publish status.
25. Write twelve unit tests with expected outcomes for empty, null, duplicate, parallel, mutability, average, and recovery cases.
26. Write a **decision record**: when to use `collectingAndThen`, when built-in collectors suffice, and when a state store or external-memory algorithm is required.

**Completion criteria:** a reviewer can explain what the collector accumulates, at what scope the finisher applies, whether results are mutable, how count/sum/average are reconciled, and why collector completion alone is insufficient for durable publication.

## Key Takeaways

**`Collectors.collectingAndThen(downstream,finisher)` collects with an existing collector and then finalizes that collector's result.** The finisher does **not** process individual elements like `map`. Inside `groupingBy`, it finalizes **each group**; outside `groupingBy`, it receives the **entire map**.

Keep mutable accumulation state scoped strictly inside the collector, then return deliberate immutable DTOs/lists/maps. `List.copyOf` and `Map.copyOf` are convenient, yet require accounting for nulls, iteration order, and shallow immutability. For averages, merge `sum/count` before dividing; for top-K, avoid sorting all N elements unnecessarily.

In `DATA_PROCESSING`, collectors **finalize values**, never replacing source identity, reference versions, watermarks, checkpoints, idempotent sinks, or transactions/manifests. **Complying with the Collector contract is one pillar of a trustworthy pipeline—not proof that outputs were safely published.**

# Splitting into Two Groups with partitioningBy

## 1. When Should Data Be Split into Exactly Two Branches?

In the **DATA_PROCESSING** module, pipelines read, normalize, filter, transform, group, join, and aggregate data using **Java Collections and the Stream API**. Not every decision requires grouping across dozens of keys. Many stages simply answer **whether one condition holds or not**:

- Is the order `CONFIRMED` or not?
- Did the record pass the quality threshold to proceed or does it need review?
- Does the event fall inside a batch/window time range or outside it?
- Is the check result allowed to be published or must it be held back?
- Should the record be routed to the priority branch or the standard branch?

When you need **two complementary groups** based on a single boolean condition, Java provides the collector:

~~~java
Collectors.partitioningBy(predicate)
~~~

It uses a `Predicate<T>` to produce a `Map<Boolean, List<T>>`, where:

- `true` holds elements matching the condition;
- `false` holds elements not matching the condition.

Unlike `filter` alone, `partitioningBy` **retains both branches in the result**. This helps reconciliation: ineligible records **do not silently vanish** from pipeline observability.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Use both overloads of `Collectors.partitioningBy` in Java 17.
2. Explain why the result always contains both `Boolean.TRUE` and `Boolean.FALSE` keys, even when one branch is empty.
3. Choose among `partitioningBy`, `filter`, and `groupingBy` based on **data grain** and processing goals.
4. Combine downstream collectors such as `counting`, `mapping`, `reducing`, `groupingBy`, and `collectingAndThen`.
5. Preserve invariants for **row counts, monetary sums, ordering, and uniqueness**.
6. Avoid dumping **invalid** or **duplicate** records into the "false branch" without an explicit policy.
7. Understand materialization costs, parallel execution, batch, streaming, and distributed processing.
8. Test branching, merging partials, and publishing results.

## 2. Model of `partitioningBy`

Given a finite set `D` and predicate `p(x)`, the two result sets are:

\[
D_{\mathrm{true}}=\{x\in D\mid p(x)\},\quad
D_{\mathrm{false}}=\{x\in D\mid \neg p(x)\}.
\]

When each element is evaluated once by **a deterministic rule**, they form a partition:

\[
D_{\mathrm{true}}\cap D_{\mathrm{false}}=\varnothing
\]

and:

\[
D_{\mathrm{true}}\cup D_{\mathrm{false}}=D.
\]

Therefore:

\[
|D|=|D_{\mathrm{true}}|+|D_{\mathrm{false}}|.
\]

This is the most important **count-conservation invariant** of the lesson. However, it only states that elements **fed into the collector** were partitioned. It **does not prove** that the reader read all source partitions, deduplicated properly, or handled invalid records per policy.

~~~mermaid
flowchart TD
    A["Validated and snapshot-locked input"] --> B["Predicate: business condition?"]
    B -->|true| C["Eligible branch"]
    B -->|false| D["Ineligible branch"]
    C --> E["Downstream collector for true"]
    D --> F["Downstream collector for false"]
    E --> G["Map<Boolean, D>"]
    F --> G
    G --> H["Reconcile true + false"]
    H --> I["Publish or route downstream"]
~~~

`D` in `Map<Boolean,D>` is the **downstream result type**, not necessarily a list of records.

### 2.1. Every Input Element Belongs to Exactly One Branch

A predicate has type:

~~~java
@FunctionalInterface
interface Predicate<T> {
    boolean test(T value);
}
~~~

`boolean` has only two values. There is no third "unknown" state in a regular `Predicate`. If the field used to evaluate the condition is `null` or fails parsing, handle it **before the collector** or model a multi-state classification; never automatically treat "uncomputable" as `false` and label it as failing a business rule.

### 2.2. The Same Condition Applies to Both Branches

A collector such as `partitioningBy(Order::isConfirmed)` does not run two independent filters. In a single collect pass, it uses the same predicate to assign each element to its branch. This reduces the risk of two differently written filters causing a record to miss both branches or land in both.

You must still ensure the predicate is **pure, stable, and non-interfering with the source**. If the predicate depends on `Random`, a changing system clock, or a shared mutable variable, reruns can classify records differently.

## 3. Two Main Overloads in Java 17

### 3.1. `partitioningBy(Predicate)`

Conceptual signature:

~~~java
static <T> Collector<T, ?, Map<Boolean, List<T>>>
partitioningBy(Predicate<? super T> predicate)
~~~

Simple example:

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

Map<Boolean, List<Integer>> partitioned =
        numbers.stream()
               .collect(Collectors.partitioningBy(
                       n -> n % 2 == 0));

System.out.println(partitioned.get(true));  // [2, 4, 6]
System.out.println(partitioned.get(false)); // [1, 3, 5]
~~~

`true` holds even numbers; `false` holds odd numbers. Writing `get(true)` uses autoboxing to `Boolean.TRUE`, with no business difference.

### 3.2. `partitioningBy(Predicate, downstream)`

Conceptual signature:

~~~java
static <T, D, A> Collector<T, ?, Map<Boolean, D>>
partitioningBy(
        Predicate<? super T> predicate,
        Collector<? super T, A, D> downstream)
~~~

The downstream decides **what to do with each branch**: keep a list, count, sum, find min/max, map elements, or group further.

Counting evens/odds:

~~~java
Map<Boolean, Long> counts = numbers.stream()
        .collect(Collectors.partitioningBy(
                n -> n % 2 == 0,
                Collectors.counting()));

System.out.println(counts.get(true));  // 3
System.out.println(counts.get(false)); // 3
~~~

Summing with a downstream:

~~~java
Map<Boolean, Integer> sums = numbers.stream()
        .collect(Collectors.partitioningBy(
                n -> n % 2 == 0,
                Collectors.summingInt(Integer::intValue)));

System.out.println(sums.get(true));  // 12
System.out.println(sums.get(false)); // 9
~~~

**Note:** these small-number examples are safe in range. When handling money, use explicit numeric types, currency/scale, and overflow policies; `summingInt` or `summingLong` does not replace business overflow checks.

### 3.3. The Result Always Contains Both Keys, Even When Empty

By the contract of `Collectors.partitioningBy`, the resulting map **always contains mappings for both `false` and `true`**. Each key's value is the downstream result for that branch, even when the branch receives zero elements.

~~~java
Map<Boolean, List<Integer>> empty =
        Stream.<Integer>empty().collect(
                Collectors.partitioningBy(x -> x > 0));

System.out.println(empty.containsKey(true));  // true
System.out.println(empty.containsKey(false)); // true
System.out.println(empty.get(true));          // []
System.out.println(empty.get(false));         // []

Map<Boolean, Long> onlyPositive =
        Stream.of(1, 2, 3).collect(
                Collectors.partitioningBy(
                        x -> x > 0,
                        Collectors.counting()));

System.out.println(onlyPositive.get(true));  // 3
System.out.println(onlyPositive.get(false)); // 0
~~~

This differs from using `groupingBy` on a Boolean key, where **a group with zero elements does not appear**. Code calling `partitioned.get(false)` can rely on both keys existing, yet **must not rely on mutability, concrete map class, or iteration order** of the returned map.

### 3.4. Do Not Assume the Map or Lists Are Mutable

Java does not guarantee the concrete class, mutability, serializability, or thread safety of the map returned by `partitioningBy`. Nor should downstream lists be treated as a long-term mutable contract just because one JDK version allows mutation. If you want an immutable snapshot you control, combine immutable data with `List.copyOf`/`Map.copyOf` at the handoff boundary.

## 4. Comparison with `filter` and `groupingBy`

| Criterion | `filter` | `partitioningBy` | `groupingBy` |
| --- | --- | --- | --- |
| Purpose | Keep only matching elements | Keep **both true/false branches** | Group by arbitrary key |
| Typical output | `Stream<T>`, after terminal `List<T>` | `Map<Boolean, List<T>>` or downstream result | `Map<K, List<T>>` or downstream result |
| Non-matching branch | Dropped from stream | Present under `false` | Depends on classifier/key |
| Number of groups | Not a grouping API | Always exactly 2 Boolean keys | Equal to distinct keys seen |
| Empty groups | None | Downstream identity value for both keys | Typically created only for observed keys |
| Separate downstream | Terminal of remaining stream | One downstream collector applied per branch | Downstream collector applied per key |
| Best suited for | Need only valid data | Need both accepted/rejected or two summaries | Multiple tenants, regions, statuses, windows |
| Pitfall | Can lose lineage of dropped rows | `false` does not explain *why* excluded | `null` keys need explicit policy; group cardinality can be huge |

### 4.1. When Only the Passing Branch Is Needed, `filter` Is Natural

~~~java
List<Order> confirmed = orders.stream()
        .filter(o -> o.status() == Status.CONFIRMED)
        .toList();
~~~

If the non-matching branch does not need to appear in output and separate ledgers/reason codes handle auditing, `filter` is cleaner. Do not build a `Map<Boolean,List<Order>>` just to discard one branch.

### 4.2. When Both Branches Are Needed, `partitioningBy` Expresses Intent Clearly

~~~java
Map<Boolean, List<Order>> split =
        orders.stream().collect(
                Collectors.partitioningBy(
                        o -> o.status() == Status.CONFIRMED));

List<Order> confirmed = split.get(true);
List<Order> notConfirmed = split.get(false);
~~~

One collect pass retains both lists. If data is large and downstream needs only **count/sum**, use a downstream reduction to avoid keeping all records in RAM.

### 4.3. Multiple Statuses Are Better Handled by `groupingBy`

If `Status` has `CONFIRMED`, `CANCELED`, `PENDING` and you must **distinguish each cause**, use:

~~~java
Map<Status, Long> byStatus = orders.stream()
        .collect(Collectors.groupingBy(
                Order::status,
                Collectors.counting()));
~~~

`partitioningBy(o -> o.status() == CONFIRMED)` tells you only **eligible / ineligible**. It does not tell how many orders are `CANCELED` versus `PENDING`. If you need both a boolean overview and detailed reasons, add a status classification or maintain a reason-code ledger.

### 4.4. `groupingBy` Can Be Nested Inside `partitioningBy`

~~~java
Map<Boolean, Map<String, Long>> byBranchAndRegion =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.groupingBy(
                        Order::region,
                        Collectors.counting())));
~~~

The result has two Boolean branches, each containing a per-region count map. Nesting helps compare **eligible/ineligible across tenants or regions**, though complexity and memory grow with actual group counts. Lock down business grain before grouping; a 1:N join can turn one order into multiple contributions even while both branches still balance on **post-join row count**.

## 5. Designing Business-Accurate Predicates

### 5.1. A Predicate Should State Clearly What It Measures

Compare:

~~~java
o -> o.status() == Status.CONFIRMED
~~~

against:

~~~java
o -> o.status() == Status.CONFIRMED
        && o.amountCents() >= 0
        && o.region() != null
~~~

The second form mixes **schema validity**, **business rules**, and possibly **quality policies** into a single flag. If `false` rises, you cannot tell whether it is due to status or bad data. Usually it is better to:

1. **Validate and normalize** inputs (nulls, invalid negative amounts, currencies, timestamps, schema versions).
2. **Select current entity / deduplicate** by grain when the source has revisions/duplicates.
3. Use the predicate for **this stage's single decision** (e.g., status `CONFIRMED`).
4. Reconcile `true`/`false` counts against records entering the collector.
5. Retain reason codes for invalid/unselected branches per policy.

### 5.2. Short-Circuiting Helps but Does Not Replace Validation

~~~java
Predicate<Order> eligible =
        o -> o.status() == Status.CONFIRMED
                && o.amountCents() >= 0;
~~~

`&&` short-circuits: the second check does not run when the first is false. Still, if `o == null`, `o.status()` throws `NullPointerException`. Writing:

~~~java
o -> o != null && o.status() == Status.CONFIRMED
~~~

avoids the exception, yet routes null elements into `false`. **That is right only if the classification contract treats null as "ineligible."** For quality gates requiring quarantine of corrupt records, classify beforehand instead of hiding errors in `false`.

### 5.3. Predicates Must Not Mutate Source State

Avoid:

~~~java
// Wrong: each test mutates an external object or shared counter.
o -> {
    auditRows.add(o);   // shared mutable side effect
    return o.isConfirmed();
}
~~~

On a parallel stream, side effects run concurrently, causing data races or non-deterministic order. A predicate using `AtomicInteger.incrementAndGet()` to "pick every third order" will branch based on thread scheduling rather than the source cut.

A good predicate is **deterministic, non-interfering, and free of shared mutable state**; relevant parameters (`ruleVersion`, cutoff time, threshold) should be pinned in the contract before collecting.

### 5.4. Time-Based Predicates Must Pin the Reference Timestamp

Do not write a "within the last 24 hours" predicate by calling `Instant.now()` per record if retries or repartitioning must yield identical results:

~~~java
// Pin the cutoff once when the logical run begins.
Instant runCut = Instant.parse("2026-11-30T00:00:00Z");
Predicate<Event> recent =
        e -> !e.eventTime().isBefore(
                runCut.minus(Duration.ofHours(24)))
                && e.eventTime().isBefore(runCut);
~~~

Import `java.time.*` and define time semantics appropriately. **Event time** differs from read time or ingestion time; for calendar days in `Asia/Ho_Chi_Minh`, use `LocalDate.atStartOfDay(ZoneId)` to compute `[start,end)` instead of assuming 24 UTC hours for every business day.

## 6. Sample Dataset: Orders Partitioned by CONFIRMED

Assume a batch contains **12 validated, deduplicated current-state orders** across three source partitions `P0,P1,P2`. Each row represents **one order state** at a locked source cut. `amountCents` shares a single currency and is non-negative.

| Partition | Order | Tenant | Region | Amount cents | Status | Branch |
| --- | --- | --- | --- | ---: | --- | --- |
| P0 | O01 | A | HCM | 1000 | CONFIRMED | true |
| P0 | O02 | A | HN | 2000 | CONFIRMED | true |
| P0 | O03 | A | HCM | 500 | CANCELED | false |
| P0 | O04 | A | HCM | 0 | CONFIRMED | true |
| P1 | O05 | B | HN | 3000 | CONFIRMED | true |
| P1 | O06 | B | HN | 1000 | CANCELED | false |
| P1 | O07 | B | HN | 4000 | CONFIRMED | true |
| P1 | O08 | B | HCM | 1500 | CONFIRMED | true |
| P2 | O09 | A | HN | 1000 | CONFIRMED | true |
| P2 | O10 | A | HCM | 500 | CONFIRMED | true |
| P2 | O11 | B | HCM | 700 | PENDING | false |
| P2 | O12 | B | HN | 2500 | CONFIRMED | true |

The `true` branch has **9 orders**, totaling **15,500 cents**. The `false` branch has **3 orders**, totaling **2,200 cents**. Across all 12 rows, total amount is:

\[
15500+2200=17700.
\]

Note: `false.sum=2200` is **the sum of amounts on orders excluded from the CONFIRMED report**; it must not be added to confirmed revenue if the contract counts only the `true` branch. Retaining `false`'s sum is strictly for reconciliation/observability and illustrating downstream reduction; for `CANCELED` records, the old amount has no current revenue meaning.

### 6.1. Results Per Partition

| Partition | True count | True sum | False count | False sum |
| --- | ---: | ---: | ---: | ---: |
| P0 | 3 | 3000 | 1 | 500 |
| P1 | 3 | 8500 | 1 | 1000 |
| P2 | 3 | 4000 | 1 | 700 |
| **Total** | **9** | **15500** | **3** | **2200** |

Verification:

\[
9+3=12
\]

and

\[
3000+8500+4000=15500,\quad 500+1000+700=2200.
\]

### 6.2. The `true` Branch Grouped by Tenant/Region

| GroupKey | True Orders | Sum cents | Count |
| --- | --- | ---: | ---: |
| (A,HCM) | O01, O04, O10 | 1500 | 3 |
| (A,HN) | O02, O09 | 3000 | 2 |
| (B,HCM) | O08 | 1500 | 1 |
| (B,HN) | O05, O07, O12 | 9500 | 3 |
| **Total** | 9 true orders | **15500** | **9** |

Computing the average for the `true` branch must use `sum/count`:

\[
average_{\mathrm{true}}=15500/9\approx1722.22\ \text{cents/order}.
\]

Never take the unweighted mean of the four group averages. Order `O04` with `amount=0` must still increment `count`; filtering out zero-amount orders instead of by status might leave `sum` unchanged while undercounting `count`.

## 7. Downstream Collectors: You Do Not Always Need Two Lists

### 7.1. `counting`: Counting Both True and False

~~~java
Map<Boolean, Long> counts = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::isConfirmed,
                Collectors.counting()));

long accepted = counts.get(true);
long notAccepted = counts.get(false);
~~~

Basic invariant: `accepted + notAccepted == orders.size()` **when `orders` is the snapshot entering the collector**. For an unbounded streaming source, this applies only to a **finite micro-batch/source cut**, not an eternal total.

### 7.2. `mapping`: Keeping Only Necessary IDs or Fields

~~~java
Map<Boolean, List<String>> ids = orders.stream()
        .collect(Collectors.partitioningBy(
                Order::isConfirmed,
                Collectors.mapping(
                        Order::orderId,
                        Collectors.toList())));
~~~

The result holds `List<String>` IDs rather than full `Order` objects. However, `Collectors.toList()` carries no API guarantee on concrete list type/mutability. If downstream needs a read-only snapshot, use `collectingAndThen(Collectors.toList(), List::copyOf)` when all IDs are non-null.

### 7.3. `summingLong`: Per-Branch Sum

~~~java
Map<Boolean, Long> amountByBranch =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.summingLong(
                            Order::amountCents)));
~~~

`summingLong` is concise syntactically, yet **does not check for overflow**. For financial amounts across many workers, use a downstream accumulator `(sum,count)` with `Math.addExact` or `BigInteger`/`BigDecimal` matching the contract.

### 7.4. `reducing`: Maintaining an Immutable Aggregate State

Define:

~~~java
record Totals(long sumCents, long count) {
    Totals plus(Totals other) {
        return new Totals(
                Math.addExact(sumCents, other.sumCents()),
                Math.addExact(count, other.count()));
    }
}
~~~

Then:

~~~java
Map<Boolean, Totals> totals =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.reducing(
                        new Totals(0L, 0L),
                        o -> new Totals(o.amountCents(), 1L),
                        Totals::plus)));
~~~

Conditions: `Totals(0,0)` is the identity, `plus` is associative over the **non-overflowing** arithmetic domain, and each record maps to exactly one `Totals(amount,1)`. `Math.addExact` **detects** overflow rather than guaranteeing every summation order works with huge canceling values; to eliminate `long` domain dependency, use a wider numeric type.

### 7.5. `groupingBy` Nested Inside `partitioningBy`

~~~java
Map<Boolean, Map<GroupKey, Long>> groupedCounts =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.groupingBy(
                        o -> new GroupKey(
                                o.tenantId(), o.region()),
                        Collectors.counting())));
~~~

When reading only the `true` branch, `groupedCounts.get(true)` returns a map of groups observed in `true`. If no `true` elements exist, the `true` key still exists, though its **inner group map will be empty** rather than pre-populated with every possible `GroupKey`.

### 7.6. `collectingAndThen`: Freezing Results at Handoff Boundaries

~~~java
Map<Boolean, List<Order>> snapshots =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        List::copyOf)));
~~~

Each branch is finished with `List.copyOf`, yielding an unmodifiable list. However, **this is still a shallow copy of elements**; if `Order` has mutable fields, business data can still change internally. With immutable records as in this example, it safely hands off lists between stages in one JVM.

### 7.7. `maxBy`: Handling Empty Branches via Optional

~~~java
Map<Boolean, Optional<Order>> largest =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.maxBy(
                        Comparator.comparingLong(
                                Order::amountCents))));
~~~

A branch with zero orders yields `Optional.empty()`; it remains the **value** of that Boolean key. If multiple orders tie for the highest amount and an authoritative winner must be chosen, add a comparator tie-breaker such as `orderId` or `sourceSequence` per business rules. Never rely on task completion order in parallel reductions.

## 8. Downstream Contract: Conditions Required Under Parallelism

A collector is more than a function turning a List into a Map. When calling `stream.parallel()`, Java may **split input into chunks**, give each an intermediate state, and merge them with the combiner.

With `Collectors.partitioningBy(predicate, downstream)`, each branch maintains a downstream accumulation state. For correctness, the downstream must obey the Collector contract and have a proper merge operation.

### 8.1. Supplier, Accumulator, Combiner, Finisher

A `Collector<T,A,R>` has four core roles:

| Component | Purpose |
| --- | --- |
| **supplier** | Create a fresh accumulation container |
| **accumulator** | Fold one element `T` into container `A` |
| **combiner** | Merge two `A` containers during parallel execution |
| **finisher** | Transform `A` into result `R` if needed |

Components must preserve **compatible identity and associativity** without corrupting the source being traversed. Never use an external global mutable map or array and let all tasks mutate it simultaneously.

### 8.2. Using a Mutable Collector Properly

`Collectors.reducing` with immutable `Totals` is easy to follow, yet allocates a `Totals` object on many additions. For large datasets, you can write a **custom downstream collector** with per-container mutable accumulation state, for example:

~~~java
static final class TotalsBuffer {
    long sum;
    long count;

    void add(Order o) {
        sum = Math.addExact(sum, o.amountCents());
        count = Math.addExact(count, 1L);
    }

    TotalsBuffer merge(TotalsBuffer other) {
        sum = Math.addExact(sum, other.sum);
        count = Math.addExact(count, other.count);
        return this;
    }

    Totals finish() {
        return new Totals(sum, count);
    }
}

// Snippet placed inside a class defining Order and Totals.
Collector<Order, TotalsBuffer, Totals> collector =
        Collector.of(
                TotalsBuffer::new,
                TotalsBuffer::add,
                TotalsBuffer::merge,
                TotalsBuffer::finish);

Map<Boolean, Totals> result = orders.parallelStream()
        .collect(Collectors.partitioningBy(
                Order::isConfirmed, collector));
~~~

Key rules:

- Each `TotalsBuffer` belongs to collector accumulation, **never a shared `static` variable**.
- `merge` combines two states accurately on `sum/count` and returns the combined container.
- Never add the `CONCURRENT` characteristic just to "go faster": if multiple threads mutate one container simultaneously, these `long` fields lack synchronization.
- Do not hand the mutable buffer to consumers as the final result; `finisher` creates an immutable `Totals`.
- `Math.addExact` detects overflow; the assumption that amounts share a currency and stay within valid addition range must still be upheld.
- Source `Order` objects are never mutated inside the accumulator or predicate.

With few groups (especially just two Boolean keys), a mutable downstream accumulator can reduce allocations. Still, measure contention, parallel task overhead, and element counts; do not assume it automatically outperforms `reducing`.

### 8.3. One `partitioningBy` Does Not Replace Multi-State Classification

Two Boolean keys cannot simultaneously represent `INVALID`, `DUPLICATE`, `FILTERED`, and `ELIGIBLE` as four distinct branches without losing information. You can place `partitioningBy` **after** earlier stages:

~~~text
Raw rows
    -> validate / quarantine invalid
    -> dedup or select current revision
    -> partitioningBy(Order::isConfirmed)
         true  -> summarize confirmed
         false -> summarize not-confirmed
~~~

For a complete audit, the ledger can look like:

\[
scanned=invalid+duplicate+notConfirmed+confirmed,
\]

following the chosen classification order with **disjoint** categories. Then `partitioningBy` conserves `confirmed+notConfirmed` **over validated, deduplicated inputs**, not directly over raw records.

## 9. Self-Contained Java 17 Example: Splitting, Reconciling, and Merging Partitions

This example simulates batch `orders-cut-2026-11-29` across three source partitions. It checks:

1. **Manifest coverage:** exact `P0,P1,P2` partitions and expected row counts per fixture.
2. **Entity uniqueness:** each `(tenantId,orderId)` appears only once in the current-state snapshot.
3. **Default collector:** splitting `List<Order>` into `true`/`false` groups.
4. **Downstream counting:** 9 `true` and 3 `false`, totaling 12.
5. **Downstream reducing:** `true` `(15500,9)`, `false` `(2200,3)`.
6. **Nested grouping:** `true` branch grouped by tenant/region produces four groups matching the reference table.
7. **Parallel equivalence:** `parallelStream()` matches sequential results.
8. **Partition merge:** computing two `Totals` per source partition and merging them into global totals.
9. **Empty branch:** both Boolean keys still exist when the collector receives empty input.
10. **Retry/duplicate partition:** a repeated source partition ID is rejected before merging.

**Scope of illustration:** all records are already normalized and represent unique current-state orders. There is no database, real source manifest, durable checkpoint, or sink transaction. Hardcoded checks in `main` are a **learning reference dataset**, not a replacement for authoritative production control totals.

### 9.1. Save as `PartitioningByExample.java`

~~~java
import java.util.*;
import java.util.stream.*;

public final class PartitioningByExample {
    private PartitioningByExample() {}

    public enum Status { CONFIRMED, CANCELED, PENDING }

    public record Order(
            String orderId,
            String tenantId,
            String region,
            long amountCents,
            Status status) {

        public Order {
            if (orderId == null || orderId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || region == null || region.isBlank()
                    || status == null || amountCents < 0) {
                throw new IllegalArgumentException(
                        "Invalid normalized order");
            }
        }

        public boolean isConfirmed() {
            return status == Status.CONFIRMED;
        }
    }

    public record OrderKey(
            String tenantId, String orderId) {}

    public record GroupKey(
            String tenantId, String region) {}

    public record Partition(
            String id, List<Order> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                        "Blank partition ID");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other, "other");
            return new Totals(
                    Math.addExact(
                            sumCents, other.sumCents()),
                    Math.addExact(
                            count, other.count()));
        }
    }

    private static final Totals ZERO =
            new Totals(0L, 0L);

    public static Map<Boolean, Totals> summarize(
            Stream<Order> source) {
        return source.collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.reducing(
                        ZERO,
                        o -> new Totals(
                                o.amountCents(), 1L),
                        Totals::plus)));
    }

    private static Map<Boolean, Map<GroupKey, Totals>>
    byBranchAndGroup(Stream<Order> source) {

        return source.collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.groupingBy(
                        o -> new GroupKey(
                            o.tenantId(), o.region()),
                        Collectors.reducing(
                            ZERO,
                            o -> new Totals(
                                o.amountCents(), 1L),
                            Totals::plus))));
    }

    // Simulate a separately defined input manifest:
    // each partition has exactly four current-state rows.
    private static final Map<String, Integer> MANIFEST =
            Map.of("P0", 4, "P1", 4, "P2", 4);

    public static void validateSnapshot(
            List<Partition> partitions) {

        Objects.requireNonNull(partitions, "partitions");

        Set<String> ids = new HashSet<>();
        Set<OrderKey> entities = new HashSet<>();

        for (Partition p : partitions) {
            if (!ids.add(p.id())) {
                throw new IllegalStateException(
                        "Repeated source partition " + p.id());
            }

            Integer expectedRows = MANIFEST.get(p.id());
            if (expectedRows == null
                    || p.rows().size() != expectedRows) {
                throw new IllegalStateException(
                        "Unexpected rows/partition: " + p.id());
            }

            for (Order o : p.rows()) {
                if (!entities.add(new OrderKey(
                        o.tenantId(), o.orderId()))) {
                    throw new IllegalStateException(
                            "Repeated current-state entity "
                                    + o.orderId());
                }
            }
        }

        if (!ids.equals(MANIFEST.keySet())) {
            throw new IllegalStateException(
                    "Missing source partition");
        }
    }

    private static Order row(
            String id,
            String tenant,
            String region,
            long cents,
            Status status) {
        return new Order(id, tenant, region, cents, status);
    }

    public static List<Partition> sample() {
        return List.of(
            new Partition("P0", List.of(
                row("O01", "A", "HCM", 1000,
                        Status.CONFIRMED),
                row("O02", "A", "HN", 2000,
                        Status.CONFIRMED),
                row("O03", "A", "HCM", 500,
                        Status.CANCELED),
                row("O04", "A", "HCM", 0,
                        Status.CONFIRMED))),
            new Partition("P1", List.of(
                row("O05", "B", "HN", 3000,
                        Status.CONFIRMED),
                row("O06", "B", "HN", 1000,
                        Status.CANCELED),
                row("O07", "B", "HN", 4000,
                        Status.CONFIRMED),
                row("O08", "B", "HCM", 1500,
                        Status.CONFIRMED))),
            new Partition("P2", List.of(
                row("O09", "A", "HN", 1000,
                        Status.CONFIRMED),
                row("O10", "A", "HCM", 500,
                        Status.CONFIRMED),
                row("O11", "B", "HCM", 700,
                        Status.PENDING),
                row("O12", "B", "HN", 2500,
                        Status.CONFIRMED))));
    }

    // Merge partials from disjoint, authoritative partitions.
    public static Map<Boolean, Totals> mergePartitions(
            List<Partition> partitions) {
        validateSnapshot(partitions);

        Map<Boolean, Totals> all = new HashMap<>();
        all.put(true, ZERO);
        all.put(false, ZERO);

        for (Partition part : partitions) {
            Map<Boolean, Totals> local =
                    summarize(part.rows().stream());

            all.merge(
                    true, local.get(true), Totals::plus);
            all.merge(
                    false, local.get(false), Totals::plus);
        }

        return Map.copyOf(all);
    }

    private static Totals sumGroups(
            Map<GroupKey, Totals> groups) {
        return groups.values().stream()
                .reduce(ZERO, Totals::plus);
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Partition> partitions = sample();
        validateSnapshot(partitions);

        List<Order> orders = partitions.stream()
                .flatMap(p -> p.rows().stream())
                .toList();

        Map<Boolean, List<Order>> split = orders.stream()
                .collect(Collectors.partitioningBy(
                        Order::isConfirmed));

        Map<Boolean, Long> counts = orders.stream()
                .collect(Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.counting()));

        Map<Boolean, Totals> sequential =
                summarize(orders.stream());
        Map<Boolean, Totals> parallel =
                summarize(orders.parallelStream());
        Map<Boolean, Totals> fromPartitions =
                mergePartitions(partitions);

        Map<Boolean, Map<GroupKey, Totals>> grouped =
                byBranchAndGroup(orders.parallelStream());

        // Projection: save only IDs, not Order references.
        Map<Boolean, List<String>> ids = orders.stream()
                .collect(Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.mapping(
                        Order::orderId, Collectors.toList())));

        // A snapshot with unmodifiable lists per branch.
        Map<Boolean, List<Order>> readOnlyBranches =
                orders.stream().collect(
                    Collectors.partitioningBy(
                        Order::isConfirmed,
                        Collectors.collectingAndThen(
                            Collectors.toList(),
                            List::copyOf)));

        // Both Boolean keys exist even for empty input.
        Map<Boolean, Long> empty = Stream.<Order>empty()
                .collect(Collectors.partitioningBy(
                        Order::isConfirmed,
                        Collectors.counting()));

        // Max with deterministic tie-break by orderId.
        Comparator<Order> byAmountThenId =
                Comparator.comparingLong(
                        Order::amountCents)
                    .thenComparing(Order::orderId);

        Map<Boolean, Optional<Order>> largest =
                orders.stream().collect(
                    Collectors.partitioningBy(
                        Order::isConfirmed,
                        Collectors.maxBy(byAmountThenId)));

        Map<Boolean, Totals> expectedTotals =
                Map.of(
                    true, new Totals(15500L, 9L),
                    false, new Totals(2200L, 3L));

        Map<GroupKey, Totals> expectedTrueGroups =
                Map.of(
                    new GroupKey("A", "HCM"),
                        new Totals(1500L, 3L),
                    new GroupKey("A", "HN"),
                        new Totals(3000L, 2L),
                    new GroupKey("B", "HCM"),
                        new Totals(1500L, 1L),
                    new GroupKey("B", "HN"),
                        new Totals(9500L, 3L));

        check(orders.size() == 12,
                "Wrong source row count");
        check(split.containsKey(true)
                        && split.containsKey(false),
                "Missing Boolean partition");
        check(split.get(true).size() == 9
                        && split.get(false).size() == 3,
                "Wrong branch sizes");
        check(counts.equals(Map.of(true, 9L, false, 3L)),
                "Wrong downstream counts");
        check(sequential.equals(expectedTotals),
                "Wrong sum/count by branch");
        check(parallel.equals(sequential),
                "Parallel result differs");
        check(fromPartitions.equals(sequential),
                "Merged partition totals differ");

        check(grouped.get(true).equals(expectedTrueGroups),
                "Wrong groups inside true branch");
        check(sumGroups(grouped.get(true))
                        .equals(sequential.get(true)),
                "True groups contradict total");
        check(sumGroups(grouped.get(false))
                        .equals(sequential.get(false)),
                "False groups contradict total");

        check(ids.get(true).size() == 9
                        && ids.get(false).size() == 3,
                "Projected IDs lost rows");
        check(readOnlyBranches.get(true).size() == 9,
                "Read-only branch lost rows");
        check(empty.containsKey(true)
                        && empty.containsKey(false)
                        && empty.get(true) == 0L
                        && empty.get(false) == 0L,
                "Empty partition contract violated");

        check(largest.get(true).orElseThrow()
                        .orderId().equals("O07"),
                "Wrong confirmed max");
        check(largest.get(false).orElseThrow()
                        .orderId().equals("O06"),
                "Wrong not-confirmed max");

        boolean duplicatePartitionRejected = false;
        try {
            validateSnapshot(List.of(
                    partitions.get(0),
                    partitions.get(1),
                    partitions.get(1)));
        } catch (IllegalStateException expected) {
            duplicatePartitionRejected = true;
        }
        check(duplicatePartitionRejected,
                "Duplicate source partition was accepted");

        long rawAmount = orders.stream()
                .map(Order::amountCents)
                .reduce(0L, Math::addExact);
        long branchAmount = Math.addExact(
                sequential.get(true).sumCents(),
                sequential.get(false).sumCents());
        check(rawAmount == 17700L
                        && rawAmount == branchAmount,
                "Physical input sum not conserved");

        System.out.println("RAW_ROWS=" + orders.size());
        System.out.println(
                "TRUE_COUNT=" + counts.get(true));
        System.out.println(
                "FALSE_COUNT=" + counts.get(false));
        System.out.println(
                "TRUE_SUM_CENTS="
                        + sequential.get(true).sumCents());
        System.out.println(
                "FALSE_SUM_CENTS="
                        + sequential.get(false).sumCents());
        System.out.println(
                "BRANCHES=" + sequential.size());
        System.out.println(
                "TRUE_GROUPS=" + grouped.get(true).size());
        System.out.println(
                "PARALLEL_EQ_SEQUENTIAL="
                        + parallel.equals(sequential));
        System.out.println(
                "PARTITIONS_EQ_SEQUENTIAL="
                        + fromPartitions.equals(sequential));
        System.out.println(
                "EMPTY_KEYS_BOTH_PRESENT="
                        + empty.keySet().equals(Set.of(true, false)));
        System.out.println(
                "DUPLICATE_PARTITION_REJECTED="
                        + duplicatePartitionRejected);

        Comparator<GroupKey> groupOrder =
                Comparator.comparing(GroupKey::tenantId)
                        .thenComparing(GroupKey::region);

        grouped.get(true).entrySet().stream()
                .sorted(Map.Entry.comparingByKey(groupOrder))
                .forEach(e -> System.out.println(
                        e.getKey() + "=" + e.getValue()));

        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.2. Expected Output of `main`

~~~text
RAW_ROWS=12
TRUE_COUNT=9
FALSE_COUNT=3
TRUE_SUM_CENTS=15500
FALSE_SUM_CENTS=2200
BRANCHES=2
TRUE_GROUPS=4
PARALLEL_EQ_SEQUENTIAL=true
PARTITIONS_EQ_SEQUENTIAL=true
EMPTY_KEYS_BOTH_PRESENT=true
DUPLICATE_PARTITION_REJECTED=true
GroupKey[tenantId=A, region=HCM]=Totals[sumCents=1500, count=3]
GroupKey[tenantId=A, region=HN]=Totals[sumCents=3000, count=2]
GroupKey[tenantId=B, region=HCM]=Totals[sumCents=1500, count=1]
GroupKey[tenantId=B, region=HN]=Totals[sumCents=9500, count=3]
CHECKS=PASS
~~~

`Map<Boolean,...>` does not guarantee iteration order for its two Boolean keys, so the program **prints each metric by explicit key** and explicitly sorts `GroupKey` when printing the group list. Because the input `List<Order>` is ordered, `ids.get(true)` also preserves encounter order for ordered-capable collectors; never treat that order as business revision order when the real source is unordered.

### 9.3. Purpose of Each Verification Step

- `split` proves `partitioningBy` retains both branches.
- `counts` proves `9+3=12`; this invariant covers **inputs entering the collector**.
- `summarize` uses downstream `reducing` to build `Totals` holding sum/count.
- `byBranchAndGroup` illustrates **nested collectors**; per-group checks detect misallocations that global totals miss.
- `parallel` compares values against sequential execution without relying on `Map` iteration order.
- `fromPartitions` merges per-partition partials with identical logic; `validateSnapshot` prevents missing/duplicate source partitions and repeated current-order keys in the fixture.
- `readOnlyBranches` produces unmodifiable branch lists, though deeper data must also be immutable.
- `empty` proves the collector returns **both keys** on zero records.
- `largest` illustrates `Optional` handling and deterministic tie-breaking.
- Checking the 17,700 total confirms the sum of both branches equals the sum of read rows; it is **not** independent proof that the business source is complete.

### 9.4. Boundaries Not Solved by This Example

- An unmodifiable Java list and `Map.copyOf` are **not a durable source snapshot**.
- `MANIFEST` is hardcoded to the fixture; production needs authoritative manifests, offset ranges, and checksums from the source system.
- There are no event-time windows, watermarks, grace periods, state TTL, or late-data corrections in the code.
- There is no real database sink, atomic publication, transaction, or source checkpoint.
- The sample snapshot contains no duplicates/revisions; production must resolve them at entity grain **before** summing.
- The code does not benchmark whether `parallelStream` improves performance for every workload; it verifies semantics on the given dataset.
- `CHECKS=PASS` in the code is the example's self-test, **not STEP 6 specialized Content QA**.

## 10. Pitfalls When Swapping Downstream Collectors

### 10.1. Do Not Confuse `counting` with `summingLong`

~~~java
Map<Boolean, Long> countByFlag =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.counting()));
~~~

`countByFlag.get(true)` is the count of `true` **records**, not the total amount. For monetary values, `summingLong` or `Totals` must be used explicitly. In the example, `count=9` and `sum=15500` are independent metrics; the zero-amount order highlights why they differ.

### 10.2. `averagingLong` Returns double, Not `(sum,count)`

~~~java
Map<Boolean, Double> averages =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.averagingLong(
                        Order::amountCents)));
~~~

`averagingLong` is convenient for viewing a single finite batch's average, but you must never compute **per-partition averages and sum/average them** to derive a global average. When merging across partitions, retries, or window updates, keep `Totals(sum,count)` and divide **after merging**.

Example:

\[
Average_{\mathrm{true}}=\frac{15500}{9}\approx 1722.22.
\]

When two source partitions have different record counts, an average of averages skews toward the smaller partition. A downstream returning only `double` also discards the denominator needed for reconciliation.

### 10.3. Downstream Collectors Do Not Turn the `false` Branch into Rejection Reasons

`false` may include `CANCELED`, `PENDING`, or other valid statuses. For a detailed breakdown:

~~~java
Map<Boolean, Map<Status, Long>> reasons =
        orders.stream().collect(
            Collectors.partitioningBy(
                Order::isConfirmed,
                Collectors.groupingBy(
                    Order::status,
                    Collectors.counting())));
~~~

Even then, "reasons" means **status-based reasons for not being confirmed**, not general data errors. Invalid/null records must already follow a dedicated quality-validation branch.

### 10.4. Do Not Retain `Map<Boolean,List<Order>>` Indefinitely If Only Summaries Are Needed

Each branch List holds references to every `Order`. Across millions of records, this wastes memory and increases GC pressure. If only two-group stats are required:

~~~java
Map<Boolean, Totals> compact =
        orders.stream().collect(
                Collectors.partitioningBy(
                    Order::isConfirmed,
                    Collectors.reducing(
                        ZERO,
                        o -> new Totals(o.amountCents(), 1),
                        Totals::plus)));
~~~

Result memory holds only **two `Totals`**, independent of input record count, though the source `orders` and intermediate objects still have cost. If the downstream is nested grouping, memory scales with observed **GroupKey**s, not merely the two Boolean keys.

### 10.5. Mutable Downstream State Is Unsafe If Replaced with Global State

`collect` permits mutable accumulation **under the Collector contract**. By contrast, the code below is unsafe on a parallel stream:

~~~java
Map<String, Long> global = new HashMap<>();

orders.parallelStream().forEach(o -> {
    String branch = o.isConfirmed() ? "true" : "false";
    global.merge(branch, 1L, Long::sum);
});
~~~

`HashMap` is not thread-safe for concurrent updates. Use `partitioningBy(...,counting())` so the framework manages accumulation and combining cleanly. Even switching to `ConcurrentHashMap` does not solve source-cut correctness, duplicates, delivery semantics, or atomic snapshots.

## 11. Batch Processing: Partitioning Cannot Replace Source Reconciliation

In finite batches, `partitioningBy` is great for getting passing/failing results in **a single pass over read data**. Still, distinguish:

1. **How many raw records were read?**
2. **How many passed validation?**
3. **How many were deduplicated or superseded by another revision?**
4. **How many remaining elements entered the collector?**
5. **How many were partitioned into `true`/`false`?**
6. **How many output rows were published?**

Specifically, output may consist of **two summaries** (two Boolean keys) even when 12 records entered the collector; never confuse output row count with source row count.

### 11.1. Properly Scoped Ledger

Suppose the raw source has 15 physical rows:

~~~text
rawScanned        = 15
invalid           = 1
duplicate         = 2
normalizedUnique  = 12
partitionTrue     = 9
partitionFalse    = 3
~~~

Two identities to verify independently:

\[
15=1+2+12
\]

and

\[
12=9+3.
\]

**This is an extended ledger example**, not `sample()` having 15 rows. `sample()` in Section 9's Java program receives **12 valid current-state orders** directly, with zero invalids or duplicates.

Common errors:

- Counting `invalid` in both the `false` branch **and** a separate quarantine branch, counting them twice.
- Dropping duplicates without tracking `duplicateCount`, making input/accepted numbers impossible to reconcile.
- Labeling `falseCount` as "all bad data" even though `false` only represents `status!=CONFIRMED`.
- Skipping source manifests and treating `true+false==rows.size()` as proof that all files were read.

### 11.2. Batch with Multiple Source Partitions

Given inputs `P0/P1/P2`:

~~~text
P0 -> partitioningBy(predicate, reducing(Totals))
P1 -> partitioningBy(predicate, reducing(Totals))
P2 -> partitioningBy(predicate, reducing(Totals))
                         |
                         v
                  Merge true with true,
                  false with false
                         |
                         v
                Global reconciliation
~~~

When merging, **never** re-run the predicate on **partial `Totals`**; partials are already summaries of partitioned records. Apply only the properly typed `Totals::plus` merge.

Conceptual snippet:

~~~java
Map<Boolean, Totals> result = new HashMap<>();
result.put(true, new Totals(0, 0));
result.put(false, new Totals(0, 0));

for (Partition part : committedPartitions) {
    Map<Boolean, Totals> partial =
            summarize(part.rows().stream());
    result.merge(true, partial.get(true), Totals::plus);
    result.merge(false, partial.get(false), Totals::plus);
}
~~~

`committedPartitions` must be **disjoint and cover the full source cut**. Mathematically sound merging alone does not prove partials came from the right manifest or rule version.

### 11.3. When Should You Retain Both `true` and `false` Lists?

- When you need to **route individual records** to two separate downstream sinks.
- When you need to audit/troubleshoot `false` records and memory allows.
- When you need to split a small batch for separate immediate processing.

When only counters, amount summaries, or a few groups are needed, use downstream collectors to avoid retaining all records. On very large inputs, materializing the full `Map<Boolean,List<Order>>` is unnecessary and creates heap/backpressure strain.

### 11.4. Publication Needs Its Own Boundary

Suppose `true` goes to the main sink and `false` to an audit store. If writing `true` succeeds and `false` fails, the job cannot claim both outputs committed cleanly. Define policies for:

- Must `false`/audit records persist durably before committing source offsets?
- Is a multi-sink transaction or outbox/checkpoint mechanism needed?
- Will retries append duplicates at one sink?
- Can `true` be published as `FINAL` while the `false` ledger has not yet persisted?

**Two branches in one Map do not automatically form an atomic two-sink transaction.**

## 12. Streaming and Micro-Batching: `partitioningBy` Computes Over a Locked Set

A **Java Stream** over a finite List can use `partitioningBy` directly. A long-lived event stream, however, involves:

- Source offsets and log partitions.
- Keyed state, revisions, deduplication, and TTL.
- Event time, processing time, and watermarks.
- Time windows, allowed lateness, and timers.
- Checkpoints/restores and sink commit logic.

Java `Collectors.partitioningBy` **does not provide any of these**.

### 12.1. Partitioning Each Micro-Batch

A micro-batch might hold 1,000 parsed events. After validation, you can run:

~~~java
Map<Boolean, Totals> batchTotals =
        batch.stream().collect(
            Collectors.partitioningBy(
                Event::isEligible,
                Collectors.reducing(
                    new Totals(0, 0),
                    e -> new Totals(
                            e.amountCents(), 1),
                    Totals::plus)));
~~~

This snippet is **conceptual**, assuming `Event` provides the necessary methods and `Totals` is defined beforehand.

If `batchTotals.get(true)` represents **new additive contributions**, it can be added to prior state provided input ranges are disjoint and business rules are additive. If it represents **current-state snapshots of already-processed entities**, adding again double-counts them.

### 12.2. Retries and Duplicate Events

Suppose event `E01` in micro-batch 10 is processed, checkpoints fail, and after restart the engine receives `E01` again:

~~~text
Batch 10 (attempt 1): E01 -> true, +1000
Batch 10 (attempt 2): E01 -> true, +1000
~~~

`partitioningBy` puts `E01` into `true` accurately both times, yet **provides no idempotency** across attempts. If a reducer adds both partials, output increases by an extra 1000.

Solutions live at the source/state/sink layer: event-ID dedup, aligned source offset and state checkpoints, revision-guarded keyed updates, or transactional/idempotent sinks. A valid `collect` call cannot eliminate duplication **across separate collect invocations**.

### 12.3. Event-Time Windows Need Explicit Start and End Bounds

For a window:

\[
W=[startInclusive,endExclusive),
\]

an event-time predicate:

~~~java
Predicate<Event> inWindow =
        e -> !e.eventTime().isBefore(start)
                && e.eventTime().isBefore(end);
~~~

only splits **the finite batch in hand** into "inside/outside window." It does not track watermarks or incorporate late events from the future. With many windows, use keyed state and proper windowing APIs rather than rescanning all historical events with `partitioningBy` every second.

An event at exactly `endExclusive` belongs to the next window, not the current one. When grouping by calendar day in `Asia/Ho_Chi_Minh`, pin `ZoneId` and convert day boundaries to ordered `Instant`s; never compare date strings or call `Instant.now()` differently across workers.

### 12.4. Late Data and Corrections

A window has already emitted `trueCount=50`, and then receives a valid late event:

- If policy allows updates: update state and publish a new result version or a delta with an operation ID.
- If beyond grace period: route to side-output/quarantine or backfill/correction per contract.
- If the event is a **revision of a past entity**: retract the old contribution and apply the new one rather than blindly incrementing `true`.
- If status changes `CANCELED→CONFIRMED`: an entity moved from `false` to `true`; resolve entity state before updating counters.

Two Boolean summaries computed per **micro-batch** are not automatically current totals for a window. Maintain consistency across source positions, keyed state, and output publication.

### 12.5. Backpressure and Memory

`partitioningBy(Predicate)` with default `toList()` holds references to every record in a batch. If the producer builds batches faster than consumers flush `true`/`false` to sinks, large queues risk OOM. Enforce bounded batch sizes, bounded queues, rate limits, and compact downstream aggregations instead of materializing unbounded history.

## 13. Distributed Processing: Boolean Partition vs. Physical Partition

The name **`partitioningBy`** is easily confused with **sharded data partitioning** in distributed systems.

| Concept | Meaning |
| --- | --- |
| `Collectors.partitioningBy` | Splits elements **within one Java Stream** into two Boolean groups |
| Source partition | Shard/log partition/file range managed by the source system |
| Key partition/shuffle | Routes records sharing a key to an owner worker for join/dedup/group |
| Output partition | How a sink stores or partitions output files/tables |
| Business partition | Scope such as tenant, date, or region |

`Collectors.partitioningBy` does not coordinate multiple JVMs, create Kafka partitions, hash-distribute data, or ensure all records for an entity reach the same worker.

### 13.1. A Worker's False/True Is Not the Full Global Result

Worker A may produce:

~~~text
sourcePartition P0 -> {true: (3000,3), false: (500,1)}
~~~

Worker B:

~~~text
sourcePartition P1 -> {true: (8500,3), false: (1000,1)}
~~~

Worker C:

~~~text
sourcePartition P2 -> {true: (4000,3), false: (700,1)}
~~~

Only after the coordinator verifies all `P0,P1,P2` arrived and merges each partial **exactly once** is the global result:

~~~text
{true: (15500,9), false: (2200,3)}
~~~

If `P2` is missing, the remaining partials still balance internally while the global result is short. If `P1` retries and emits two partials for the same scope, adding both inflates sum and count.

### 13.2. Sum/Count Is Associative but Not Idempotent

For `Totals(sum,count)`:

\[
(s_1,c_1)\oplus(s_2,c_2)
=(s_1+s_2,c_1+c_2).
\]

Within exact non-overflowing numbers, merging is associative with identity `(0,0)`. However:

\[
x\oplus x \neq x
\]

in general, because adding a partial twice produces **two contributions**. Therefore distinguish:

- **Associativity:** regrouping merges leaves the result unchanged.
- **Commutativity:** reordering partials leaves the result unchanged.
- **Idempotency:** reprocessing the same logical partial **does not** change the committed result.

`partitioningBy` does not provide cross-run idempotency. It only splits two branches inside a single `collect`.

### 13.3. Repartitioning and Hot Keys

If rescaling splits `P1` into `P1a/P1b`, the coordinator must update its manifest/generation so old `P1` is never merged **alongside** the two new splits covering the same data.

If one region/tenant holds 90% of records, nested `groupingBy` can hit hot-key bottlenecks when reducing per region. `partitioningBy` has only two Boolean buckets and does not cure business-key skew. You may need local pre-aggregation, entity-key partitioning, backpressure, and sharding strategies while keeping merge and correction semantics intact.

### 13.4. Fencing Out Stale Writers

Worker A loses its lease after a long GC pause; Worker B takes over the source partition and publishes a new result version. A wakes up and attempts to commit its stale partial. Without checking owner epoch, source cut, and result version at the sink/coordinator, A can overwrite newer data. A locally consistent `Map<Boolean,Totals>` inside A **does not prove A still owns publication rights**.

## 14. Performance and Memory: Downstream Collectors Matter More Than Two Boolean Keys

Given `n` input records, evaluating the predicate is typically linear in `n`, plus downstream cost. Allocation and memory state depend heavily on **the downstream collector**:

| Downstream | State/Output Retained | Trade-Off |
| --- | --- | --- |
| No explicit downstream | Two `List<T>` holding references | Retains every element, convenient for routing |
| `counting()` | Two counters | Very compact, retains no records |
| `summingLong()` | Two `long` sums | Compact, must guard overflow |
| `reducing(Totals)` | Two aggregate states + intermediate objects | Easy to prove sum/count correctness |
| Custom `Collector.of` mutable buffer | Two internal buffers + finished states | Can cut allocations; requires right combiner |
| `mapping(...,toList())` | Two lists of projected values | Can shrink retained payload, still O(n) |
| `groupingBy(...)` | Two maps with total group keys | Memory grows with key cardinality |
| `maxBy(...)` | Two `Optional<T>` | Does not keep all records; needs tie-breaker |
| `collectingAndThen(toList(),List::copyOf)` | Two frozen lists | Extra copy, shallow, memory cost |

### 14.1. Do Not Assume `parallelStream()` Is Faster

`parallelStream()` incurs task splitting, scheduling, combining, and memory overhead. On dozens or hundreds of rows, overhead can outweigh gains. On millions of records, speedup depends on:

- Predicate complexity.
- Per-record mapping/validation cost.
- Source type and split quality.
- Core count and contention with other tasks.
- Downstream reducer memory allocation.
- Cardinality/hot keys in nested grouping.
- Encounter-order preservation requirements.
- Downstream throughput and backpressure.
- Overflow/rounding under altered merge trees.

Never benchmark production using a 12-record example. Measure realistic workloads, warm up the JVM, monitor GC/allocations and p95 latency, and **reconcile identical outputs** before comparing speeds.

### 14.2. Two `filter` Passes vs. One `partitioningBy`

When you need both branches, you could write:

~~~java
List<Order> yes = orders.stream()
        .filter(Order::isConfirmed)
        .toList();

List<Order> no = orders.stream()
        .filter(o -> !o.isConfirmed())
        .toList();
~~~

This traverses the input **twice** and evaluates two conditions. With an immutable List and pure predicates, results are valid; for a **single-use** stream or stateful/side-effecting source, you cannot reuse the same `Stream` object for the second terminal op.

`partitioningBy` is usually clearer and traverses the input once when **both branches are needed**. If you need only the `true` branch, `filter` is cheaper and clearer because it avoids materializing `false`.

### 14.3. Element Ordering

On an **ordered stream**, default list partitioning preserves encounter-order semantics inside each branch when the downstream collector supports order. Yet `Map<Boolean,...>` **assigns no business-meaningful key order**. When writing deterministic files, access `get(false)` and `get(true)` explicitly or sort output keys.

If the source is unordered or uses an `UNORDERED` collector, do not assume output lists match a fixed sequence order. And **encounter order** need not equal source event-time or revision order; they often diverge in streaming.

### 14.4. Freezing Results Before Handoff

An in-memory `Map<Boolean,List<Order>>` may hold references to mutable `Order` objects; if producers keep mutating them, consumers observe post-collect mutations. For safe read snapshots, use immutable DTOs/records and defensive copies at boundaries. `List.copyOf`/`Map.copyOf` are **shallow snapshots**, not engine-level source cuts or transactions.

## 15. Proper Reconciliation: Source, Collector, and Publication Are Three Distinct Layers

A balanced `Map<Boolean,Totals>` pair can still be wrong if a source partition was skipped or an event was double-counted before the collector ran. Distinguish:

| Layer | Evidence | Detects |
| --- | --- | --- |
| **Source coverage** | Snapshot ID, manifest, source ranges, expected counts/checksums | Missing or duplicated inputs before collector |
| **Collector consistency** | `trueCount+falseCount=inputCount`, branch/GroupKey totals | Misclassification or dropped contributions in read input |
| **Publication consistency** | Result version, transaction, commit ID/fencing, sink readback | Duplicated output, partial writes, stale writer overwrites |

If the raw source has 15 physical records—1 invalid, 2 duplicates, and 12 valid current-state records—two equations hold:

\[
15=1+2+12,\qquad12=9+3.
\]

This is an **extended scenario**; Section 9's Java example receives the 12 valid current-state rows directly, so it has no invalid/dedup step in code.

### 15.1. Count and Sum Conservation

\[
InputCount=TrueCount+FalseCount.
\]

When every input row has a valid numeric amount in the same currency:

\[
InputAmount=TrueAmount+FalseAmount.
\]

In the sample dataset:

\[
12=9+3,\qquad17700=15500+2200.
\]

Inside the `true` branch, when each record belongs to exactly one `GroupKey`:

\[
\sum_g count_g=9,\quad\sum_g sum_g=15500.
\]

**Do not call `falseAmount=2200` "unconfirmed revenue"**: `false` mixes `CANCELED` and `PENDING`; to measure pending amounts, break down further by detailed status.

### 15.2. Conserving Totals Does Not Prove Business Correctness

- Dropping a zero-amount order leaves `sum` unchanged while `count` is wrong.
- Dropping one 1000-cent order and double-counting another 1000-cent order preserves `sum` while breaking uniqueness.
- Moving an order from `HCM` to `HN` preserves global `trueSum` while per-region figures are wrong.
- Swapping `true`/`false` on two equal-amount orders preserves branch sums while breaking business rules.
- Dropping `P2` before the collector leaves `P0/P1` totals internally balanced while the source is incomplete.

Combine **manifests, grain, entity uniqueness, counters, per-group results, and result versions**. If a 1:N join occurs before partitioning, `trueCount+falseCount` counts **post-join rows**, not necessarily unique orders.

## 16. Test Matrix for `partitioningBy`

| Case | Pass Condition |
| --- | --- |
| 1..6, even-number predicate | `true` `[2,4,6]`, `false` `[1,3,5]` |
| Empty stream | Both Boolean keys exist |
| All-true input | `false` gets downstream empty value |
| All-false input | `true` gets downstream empty value |
| `counting` on empty input | Both counts equal `0` |
| `maxBy` on empty branch | `Optional.empty()` |
| `CANCELED`, `PENDING` | `false` when predicate is `CONFIRMED` |
| Invalid `null` element | Validation rejects before collector |
| Negative amount violating contract | Quarantined/rejected, never silently routed to `false` |
| `CONFIRMED` order with `amount=0` | `true` count increments by 1, sum increases by 0 |
| 12 sample orders | `true=9`, `false=3` |
| True/false sums | `15500`/`2200` cents |
| Source amount conservation | `17700=15500+2200` |
| Mapping `Order → orderId` | Each record lands in exactly one ID list |
| Nested `groupingBy` | 4 `true` `GroupKey`s matching table |
| Per-group sum/count | Matches branch `Totals` |
| `collectingAndThen(toList,List.copyOf)` | Direct mutation of branch List rejected |
| Outer `Map` iteration order | No reliance on key order |
| `parallelStream` | Summary equals sequential on locked input |
| Predicate with shared mutable counter | Rejected as interfering |
| Predicate using changing clock | Source/run cut pinned |
| Custom downstream `Collector.of` | Supplier, accumulator, combiner, finisher follow contract |
| Long sum exceeding range | Overflow detected or wider numeric type used |
| Average | Uses global `sum/count`, not average of averages |
| Missing source `P2` | Manifest coverage FAILS |
| `P1` submitted twice on retry | Two logical partials never merged twice |
| Duplicate `OrderKey` | Deduplicated/resolved or blocked before collector |
| 1:N join | Reconciled at post-join grain |
| Same amount, different currencies | Never added together directly |
| Exclusive event-time window boundary | Event at `end` belongs to next window |
| Late event after `FINAL` | Correction/side-output per contract |
| Crash after sink before source checkpoint | Replay does not duplicate effects |
| Stale writer loses lease | Fencing blocks commit |
| Scaling 4→12 workers | Same source cut/rules produce identical business result |
| Two branches written to two sinks | Job not marked `FINAL` if either mandatory sink uncommitted |

### 16.1. Property-Based Tests

A generator should cover empty inputs, all-true, all-false, mixed statuses, zero amounts, duplicates and nulls (passed through validation), multiple regions, hot keys, and differing source cuts/versions.

Properties worth checking:

1. **Completeness by occurrence:** for valid lists, `true.size()+false.size()==input.size()`.
2. **Disjointness:** every input position/element goes into exactly one branch; do not use `Set` if two equal input occurrences must each be counted.
3. **Predicate agreement:** every element in `true` satisfies the pinned predicate; every element in `false` does not.
4. **Empty group guarantee:** both keys exist, even on empty input.
5. **Downstream equivalence:** `counting` matches the sizes of the two Lists on the same snapshot.
6. **Numeric conservation:** sum of both branches equals input sum within valid numeric range and single currency.
7. **Group conservation:** summing `Totals` across nested `GroupKey`s equals branch `Totals`.
8. **Permutation invariance:** with pure predicates and commutative sum/count, reordering input preserves totals (do not require List output order to stay equal after shuffling input).
9. **Partition invariance:** splitting an input into disjoint parts and merging partials yields identical totals.
10. **Retry idempotency:** the coordinator never adds the same committed partial twice; `Totals::plus` itself is not idempotent.
11. **Sequential/parallel equivalence:** compare by values, not `Map.entrySet` order.
12. **No interference:** never mutate sources/DTOs inside predicates or downstream collectors.
13. **Reference stability:** identical source cut, rule version, and dimension version yield identical results.
14. **Publication safety:** an older result version never overwrites a newly committed one.

Property tests do not replace integration/fault tests around source brokers, checkpoints, and sinks.

## 17. Diagnosing Common Failures

### 17.1. `false` Labeled as "Invalid"

If `falseCount=500`, that only means **500 records did not satisfy the predicate**, not necessarily schema/source errors. With `Order::isConfirmed`, `CANCELED` and `PENDING` are valid statuses. Rename to `notConfirmedCount`, and track `invalidCount`/quarantine separately.

### 17.2. Only One Branch Has Elements

Some developers expect `map.get(false)==null` on all-true inputs. Yet `partitioningBy` **still contains the `false` key**: an empty List for `toList`, `0` for `counting`, empty `Optional` for `maxBy`. Never fabricate dummy Orders or treat null as empty.

### 17.3. Changing Downstream Changes Result Type

Switching from `partitioningBy(predicate)` to `partitioningBy(predicate,counting())` changes the value type from `List<T>` to `Long`. Consumers can no longer call `.size()` on values. Use explicit generic types and test API contracts.

### 17.4. Predicates with Nulls, Side Effects, or Unpinned Clocks

If `Order::status` throws on null or a predicate appends records to a global list, `partitioningBy` cannot fix it. Validate upfront, keep predicates pure, and pin cutoff/rule versions rather than calling `Instant.now()` repeatedly. Never use a shared counter to pick "every Nth record" on parallel streams.

### 17.5. Globally Right, Tenant-Wrong

`trueSum=15500` can still pass even if a record landed in the wrong region/tenant. Verify full `GroupKey` dimensions and compare per-tenant/per-region outputs against authoritative control totals. Avoid relying on `HashMap`/`Map.copyOf` iteration order for deterministic file output.

### 17.6. Parallel Differs from Sequential

Investigate shared mutable predicate/downstream state, concurrent source mutation, broken combiners, unstable duplicates/revisions, or floating-point rounding. For integer sum/count, `Math.addExact` checks overflow; if large canceling numbers can temporarily exceed `long`, consider `BigInteger` rather than assuming every `long` reduction tree is safe.

### 17.7. JVM Runs Out of Memory Retaining Two Lists

`Map<Boolean,List<Order>>` keeps references to all records after `collect`. When only counters/sums are needed, switch to `counting`/`reducing` or a custom collector. When routing records, batch in bounded chunks with bounded queues/backpressure; never collect an unbounded event stream into RAM.

## 18. Practice Exercises with Answers

### 18.1. Even/Odd

~~~java
Map<Boolean, List<Integer>> result =
        List.of(2, 7, 8, 11).stream()
            .collect(Collectors.partitioningBy(
                    n -> n % 2 == 0));
~~~

**Answer:** `result.get(true)=[2,8]`, `result.get(false)=[7,11]` in encounter order. Do not assume the outer map iterates `true` before `false`.

### 18.2. Empty Stream

~~~java
Map<Boolean, Long> counts = Stream.<String>empty()
        .collect(Collectors.partitioningBy(
                String::isBlank, Collectors.counting()));
~~~

**Answer:** Both `true` and `false` keys exist, each mapped to `0L`.

### 18.3. All-True Input

**Question:** Does `partitioningBy(n -> n>0)` on `[1,2,3]` have a `false` key?

**Answer:** Yes; the `false` value is an empty List under the default overload.

### 18.4. 12 Orders in the Sample Table

**Question:** How many are `CONFIRMED`, and what are the branch sums?

**Answer:** `true=9` orders, `15500` cents; `false=3` orders, `2200` cents. `false` does not imply the `2200` is valid revenue.

### 18.5. Zero-Amount Order

**Question:** `O04` is `CONFIRMED` with `amount=0`; does it belong to `true`?

**Answer:** Yes, because the predicate checks status. It increments count by 1 without increasing sum.

### 18.6. Only the Accepted List Needed

**Question:** Choose `filter` or `partitioningBy`?

**Answer:** `filter` is natural when the `false` branch is unneeded and lineage of dropped records is tracked elsewhere.

### 18.7. Counting Three Statuses

**Question:** Need individual counts for `CONFIRMED`, `CANCELED`, `PENDING`.

**Answer:** `groupingBy(Order::status, counting())` fits better. `partitioningBy(Order::isConfirmed)` creates only two branches; you can nest `groupingBy` inside it for details.

### 18.8. Empty Branch and `maxBy`

**Answer:** The empty Boolean key maps to `Optional.empty()`, not `null` and not a fake Order.

### 18.9. Missing `P2` While Remaining Partitions Balance

**Answer:** Do not publish `FINAL`; inspect manifests/source ranges and control totals. `true+false=inputSeen` does not prove full source coverage.

### 18.10. `P1` Sends Two Partials After Retry

**Answer:** Merge only one committed partial per logical partition/source cut; `Totals::plus` is associative, not idempotent.

### 18.11. Two Currencies in the Same `true` Branch

**Answer:** Never add USD and VND `amountCents` as a single unit. Include `currency` in grouping or convert using pinned exchange rates/as-of versions.

### 18.12. 1:N Join Creates Three Rows for One Order

**Answer:** The collector counts three **joined rows**. If unique order counts are needed, resolve grain/cardinality before aggregating.

### 18.13. Late Event After Window `FINAL`

**Answer:** A batch collector on old data does not update automatically. The streaming layer must apply allowed lateness, correction versions, or side outputs per contract.

### 18.14. Writing Two Branches to Two Sinks

**Answer:** Collector completion does not mean both sinks committed. Require durable staging, quality gates, and proper commit/checkpoint/idempotency protocols before calling the job `FINAL`.

## 19. Pre-Pipeline Application Checklist

- **Source:** Are snapshot/cut, manifest, expected partitions/offset ranges locked?
- **Grain:** Is each input a physical event, current entity, or joined contribution?
- **Validation:** Are nulls, schemas, currencies, and negative amounts handled per policy before collector?
- **Dedup/revision:** Can one entity be summed across multiple versions?
- **Predicate:** Is the true/false condition business-accurate and deterministic?
- **Naming:** Is `false` properly named instead of confused with `invalid`?
- **Empty:** Can consumers handle both Boolean keys when one branch is empty?
- **Downstream:** Do you need List, count, sum, grouped map, max, or immutable snapshot?
- **State:** Do mutable accumulators have proper supplier/combiner and avoid global shared state?
- **Numerics:** Are count/sum/average, overflow, currency, and scale controlled?
- **Grouping:** Does `GroupKey` include tenant, region, date, window, and currency as needed?
- **Conservation:** Do `inputCount=trueCount+falseCount` and per-group sum/count hold?
- **Completeness:** Reconciled against source manifests, not merely read inputs?
- **Parallel:** Are predicates/collectors non-interfering and sequential/parallel equivalent?
- **Batch:** Are partials free of gaps/duplicates, and retries guarded against double-adding attempts?
- **Streaming:** Are watermarks, late data, retractions, state TTL, and checkpoints contracted?
- **Distributed:** Are ownership, repartitioning, hot keys, and fencing verified?
- **Publication:** Do true/false sinks have commit markers and result versions?
- **Memory:** Do we need to retain all records or only compact summaries?
- **Tests:** Do tests cover empty, all-true/all-false, null, amount=0, duplicates, joins, overflow, crashes, and retries?

## 20. Summary: Two Boolean Branches Do Not Replace a Data Processing Contract

`Collectors.partitioningBy` is a clean choice when **splitting a finite input set into two complementary groups** by a `Predicate`. The default overload returns `Map<Boolean,List<T>>`; the downstream overload enables counting, summing, mapping, finding extrema, and further grouping inside each branch. Results always contain **both Boolean keys**, even when one branch is empty.

In `DATA_PROCESSING`, the greatest value of `partitioningBy` is not merely concise syntax, but preserving **both passing and non-passing branches** for routing and reconciliation. Still, the collector does not clean data, resolve revisions, deduplicate, manage event-time windows, enforce backpressure, build consistent distributed snapshots, or atomically commit two sinks. To get reliable results from Java Collections/Stream API through batch, streaming, and distributed pipelines, lock down **source cuts, grain, predicates, downstream accumulators, source coverage, retries, and publication contracts**. Once those are right, true/false partitioning becomes a trustworthy pipeline stage rather than merely a readable Map.

# Using toMap with Duplicate-Key Merge Rules

In a Java payment-processing pipeline, two records can share the same `(tenantId, orderId)` while differing in **revision**: the first creates an order for 100 VND, the next updates it to 150 VND, and a subsequent delivery resends the update. Calling `Collectors.toMap(Order::key, Function.identity())` without specifying how to handle duplicate keys causes the program to **throw `IllegalStateException`** as soon as an existing key is encountered. "Fixing" it by arbitrarily keeping the first or last entry in arrival order can cause the system to **regress state**, miscalculate revenue, or yield different results under parallel execution.

This lesson focuses on **`Collectors.toMap` with a merge function**: selecting the proper business key, deciding what happens when multiple values map to one key, distinguishing **duplicates**, **new revisions**, **stale revisions**, and **conflicts**, and keeping results **deterministic, reconcilable, and retry-safe**.

This lesson belongs to the **Collector** chapter of the **DATA_PROCESSING** module. The concepts apply to **normalization, filtering, transformation, grouping, joining, and aggregation** pipelines using **Java 17, Collections, and the Stream API**, with dedicated notes on **batch, streaming, distributed processing, state, time windows, backpressure, errors, and output guarantees**.

## 1. Understanding the True Nature of Duplicate Keys

Suppose a log contains the following changes:

```text
tenant=T1, order=O1, revision=1, status=PAID, amount=100
tenant=T1, order=O1, revision=2, status=PAID, amount=150
tenant=T1, order=O1, revision=2, status=PAID, amount=150  (duplicate delivery)
tenant=T2, order=O1, revision=1, status=PAID, amount=300
```

If the goal is the **current state of each order**:

```text
T1/O1 -> revision 2, PAID 150
T2/O1 -> revision 1, PAID 300
```

If the goal is the **history of all changes**, a `Map<OrderKey, Change>` holding one value per order is **insufficient**, because it intentionally retains only one change. You must choose map keys, values, and merge semantics according to the data requirements.

### 1.1. Distinguishing Situations Commonly Labeled "Duplicates"

| Situation | Example | Underlying Nature | Correct Decision Under Sample Contract |
| --- | --- | --- | --- |
| **Duplicate delivery** | `T1/O1/rev2/150` appears twice identically | Same logical change resent | Single effect; record duplicate delivery |
| **New revision** | `Rev1/100` then `rev2/150` | Valid business update | Select newer revision for latest state |
| **Stale revision** | `Rev1` arrives after `rev2` | Older in business order | Do not regress latest state |
| **Conflicting revision** | Two `rev2` records, one 150, one 999 | Same key and version, differing payload | Stop/quarantine conflict; never pick silently |
| **Cross-tenant same ID** | `T1/O1` and `T2/O1` | Two **distinct** orders | Key must include `tenantId` |
| **Invalid input** | Negative amount or malformed timestamp | Contract violation prior to merge | `REJECTED` with `sourceRef` and reason |
| **Multiple facts per group** | Multiple orders on same day and tenant | Valid contributions from different orders | Sum `count/sum`; do **not** pick one order |
| **1–N join** | One fact matches three dimension rows | Cardinality created by join | Follow join contract; never arbitrarily "keep last" |

**No single merge function fits every table.** For latest order state, "higher revision wins" can be right; for aggregates, "sum all valid contributions" is right; for configuration lookup maps, "duplicate key is an error" is often the safest policy.

### 1.2. Setting the Right Key Identity

```java
record OrderKey(String tenantId, String orderId) {}
record RevisionKey(OrderKey key, int revision) {}
```

`OrderKey` is for latest state. `RevisionKey` is for verifying that **each revision has exactly one canonical content**. In Java, `record` automatically provides component-wise `equals` and `hashCode`, making it well-suited as a key once components are normalized and never mutated.

Using `orderId` alone causes `T1/O1` and `T2/O1` to collide despite being separate orders. Using `(tenantId, orderId, sourceOffset)` for latest state turns one order into multiple keys, breaking revision resolution.

### 1.3. "Duplicate Keys" Do Not Automatically Mean "Bad Data"

A stream transforming into `Map<GroupKey, Stats>` may legitimately expect **millions of records sharing a `GroupKey`** that must be merged by addition. Conversely, turning a list of unique configuration entries into a map means **any duplicate key** is likely a configuration bug.

Before writing `toMap`, ask:

1. What **business unit** does a key represent?
2. Is each key allowed to have multiple records?
3. If so, are they **multiple revisions, multiple deliveries, or multiple independent contributions**?
4. Do we need **latest**, **first**, **sum**, **min/max**, **list**, or **error**?
5. Is arrival order guaranteed to match business order?
6. Must it handle parallel execution, partitioning, and replay?

## 2. Overloads of `Collectors.toMap`

Java 17 provides three common overloads:

```java
// 1) Default: duplicate key -> IllegalStateException.
Collectors.toMap(keyMapper, valueMapper)

// 2) With merge function.
Collectors.toMap(keyMapper, valueMapper, mergeFunction)

// 3) With merge function and Map supplier.
Collectors.toMap(
    keyMapper, valueMapper, mergeFunction, mapSupplier)
```

### 2.1. Two-Argument Form: When Keys Must Truly Be Unique

```java
record Product(String code, int price) {}

Map<String, Integer> byCode = List.of(
    new Product("A", 100),
    new Product("B", 200)
).stream().collect(
    Collectors.toMap(Product::code, Product::price)
);
```

This snippet illustrates `toMap` when `code` is unique. Adding another product with `code="A"` causes the collector to throw `IllegalStateException`. This is helpful behavior when the business contract **forbids duplicate keys**—you should not always "fix" it by adding a merge function.

This concise snippet uses a local record inside a Java 17 method, declared **before use**. In a complete program, you can also declare records at class level as in Section 7.

### 2.2. Three-Argument Form: Merging Same-Key Values

```java
Map<String, Integer> merged = List.of(
    new Product("A", 100),
    new Product("A", 200),
    new Product("B", 50)
).stream().collect(
    Collectors.toMap(
        Product::code,
        Product::price,
        Integer::sum
    )
);

// merged: A=300, B=50
```

`Integer::sum` is right **if** the two records are **two contributions to be added**. It is **wrong** if `A/200` is a **new price replacing the old price**, because summing to 300 does not reflect the current price.

### 2.3. Four-Argument Form: Choosing an Explicit Map Type

```java
Map<String, Integer> sorted = products.stream().collect(
    Collectors.toMap(
        Product::code,
        Product::price,
        Integer::sum,
        TreeMap::new
    )
);
```

`TreeMap::new` ensures iteration follows key order when keys have a consistent natural ordering. You can use `LinkedHashMap::new` to preserve iteration order when encounter order is desired **and the stream/collector actually maintains that contract**; never rely on `HashMap` iteration order as a business tie-breaker.

### 2.4. What Does the Merge Function Receive?

The merge parameter type is:

```java
BinaryOperator<V> mergeFunction
```

It takes **two values** mapped to the same key being merged:

```java
(existingValue, incomingValue) -> mergedValue
```

Never assume the first argument is **always the earlier-arriving record** in every mode: on parallel streams, the framework may merge **two intermediate result maps**. Merge invocation order depends on the execution tree. A merge function is generally correct only if **its contract does not depend on scheduling**, or if you deliberately use a sequential pipeline with guaranteed encounter order and documented limits.

### 2.5. Map Merge Semantics and `null` Values

The collector must produce a value per key and merge via the map. In Java 17, standard `toMap` overloads **must not allow `valueMapper` to return `null`** (it can throw `NullPointerException`), and a merge function returning `null` removes the mapping per `Map.merge` semantics. Never use `null` to represent "ineligible" or "missing lookup":

```java
// Avoid: returning null to drop records.
Collectors.toMap(
    Event::key,
    event -> event.isEligible() ? event : null,
    (a, b) -> a
);

// Prefer: classify/filter before entering toMap.
eligibleEvents.stream().collect(
    Collectors.toMap(
        Event::key,
        Function.identity(),
        mergePolicy
    )
);
```

For parse errors, route to `REJECTED` with a reason and `sourceRef`; for unready dimensions, route to `PENDING` and retry per contract rather than setting a null value and dropping events.

## 3. Choosing a Merge Function by Business Meaning

### 3.1. "Keep First" and "Keep Last"

Two common lambdas:

```java
(oldValue, newValue) -> oldValue  // keeps first argument
(oldValue, newValue) -> newValue  // keeps second argument
```

These can work when you have a **strictly sequential, well-defined encounter order** and intentionally pick first/last by source order. In event processing, however:

- A higher offset **does not automatically mean a newer revision** when multiple source partitions, CDC replays, or late arrivals exist;
- "Arriving later" depends on network timing and worker scheduling in distributed systems;
- Retries alter how many times a record is seen;
- On parallel streams, selecting by merge position may not reflect business time.

If you need the "latest revision," **compare the actual revision** rather than picking `newValue` merely because the parameter is named "new."

### 3.2. Selecting the Highest Revision

A rule when the key is `OrderKey` and values carry `revision`:

```java
(a, b) -> a.revision() > b.revision() ? a : b
```

This rule is **insufficient** when revisions are equal yet payloads differ. Returning `b` on ties can silently hide a conflict. Check instead:

```java
static Change newest(Change a, Change b) {
    if (a.revision() > b.revision()) return a;
    if (b.revision() > a.revision()) return b;
    if (!a.equals(b)) {
        throw new IllegalStateException(
            "CONFLICT_SAME_ORDER_AND_REVISION");
    }
    return a;
}
```

**A deeper trap:** if a stream contains two **revision 1 records with different payloads** and one revision 2 record, max-revision can discard both rev1 entries before they are ever compared directly to each other; depending on the combine tree, **a conflict at an older revision can be masked**. Therefore, if the contract requires detecting every historical conflict, **verify consistency per `(OrderKey, revision)` first**, and only then select the highest revision per `OrderKey`. Section 7's program uses this exact **two-stage `toMap`** strategy.

### 3.3. Summing Contributions

For **append-only** data that is already deduplicated where each record is a contribution:

```java
record Stats(long count, BigDecimal sum) {
    Stats plus(Stats other) {
        return new Stats(
            Math.addExact(count, other.count),
            sum.add(other.sum)
        );
    }
}

Map<GroupKey, Stats> aggregate = paidEvents.stream().collect(
    Collectors.toMap(
        Event::group,
        e -> new Stats(1, e.amount()),
        Stats::plus,
        TreeMap::new
    )
);
```

Here duplicate `GroupKey` entries are **normal** because multiple facts contribute to one group. `Stats::plus` works because adding counts and amounts is associative within the agreed value domain. `Math.addExact` detects `long` overflow on `count` instead of silently wrapping around.

**Important:** if the input is a changelog of `-old/+new` records, do not sum all revisions as new transactions. Resolve entity state, retractions, and eligibility before aggregating.

### 3.4. Selecting Extrema

```java
// Keep the largest value per key.
(a, b) -> a.compareTo(b) >= 0 ? a : b
```

Taking the max works when values are immutable scores and only the extremum is needed. If candidates share the **same score with different identities**, provide a deterministic tie-breaker or retain the list per requirements. If a correction invalidates the current maximum, retaining only the old max is **insufficient to recover the new max** once other records have been discarded.

### 3.5. Joining Strings or Combining Lists

```java
(left, right) -> left + "," + right
```

Results depend on order, and repeated `String` concatenation creates many allocations. For multiple values per key, `Collectors.groupingBy(..., mapping(..., toList()))` or an appropriate collector is usually clearer. If ordered merging is genuinely needed, define an **order key** rather than relying by chance on parallel merge order.

### 3.6. Never Auto-Merge When Duplicate Keys Must Be Errors

For example, a configuration table allows only one definition per `ruleCode`. Given two records:

```text
ruleCode=VAT_RATE -> 5%
ruleCode=VAT_RATE -> 8%
```

Arbitrarily choosing one is a **dangerous data error**. Keep `toMap(keyMapper,valueMapper)` to fail fast, or supply a merge function that **throws an error with the business key and context**. If you need the `sourceRef` of both records, store metadata in the value or run a dedicated validation pass first.

## 4. Merging Correctly on Parallel Streams and Distributed Data

When using `stream().parallel()` or `parallelStream()`, values may be gathered into **multiple intermediate maps** and then combined. Therefore the merge function generally needs the following properties so the result is independent of partitioning:

### 4.1. Associativity

For a merge function `merge`:

```text
merge(merge(a,b),c) == merge(a,merge(b,c))
```

Integer addition without overflow and exact `BigDecimal` addition in the same currency/unit are associative in **mathematical value**. Subtraction is not associative:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Never use `(a,b)->a-b` as a parallel collector merger if you expect a deterministic result independent of merge grouping.

### 4.2. Commutativity

```text
merge(a,b) == merge(b,a)
```

If the stream/collector is unordered or data arrives from multiple partitions, which candidate lands on the left or right can vary. `max(revision)` is commutative when **each revision has a verified unique payload**; `(a,b)->a` is not commutative if `a≠b`.

In a collector with guaranteed encounter order, an associative but non-commutative merge can sometimes be meaningful (such as ordered string concatenation), but you **must not assume** that rule holds for `toConcurrentMap`, distributed shuffles, or out-of-order replays.

### 4.3. Idempotence

```text
merge(a,a) == a
```

For selecting **latest entity state**, this property is helpful: duplicate deliveries of the same revision and payload do not alter state. Meanwhile, **addition** is not idempotent:

```text
sum(100,100) = 200, not 100
```

Hence you **must deduplicate at the right layer** before applying `Stats::plus`. An adding reducer is correct for two distinct transactions of 100 VND each, but wrong for **two deliveries of the same transaction**.

### 4.4. Property Selection Table

| Merge Rule | Associative | Commutative | Idempotent | Appropriate For |
| --- | --- | --- | --- | --- |
| `BigDecimal::add` (exact values, deduplicated) | Yes (by value) | Yes | **No** | Summing independent contributions |
| `Math.max` | Yes | Yes | Yes | Keeping max when there are no retractions |
| `min/max by unique revision` | Yes | Yes | Yes | Latest state from a changelog |
| `(a,b)->a` | Yes | **No** | Yes | First encounter under strict ordering contract |
| `(a,b)->b` | Yes | **No** | Yes | Last encounter under strict ordering contract |
| `(a,b)->a-b` | **No** | No | No | Unsuitable as a parallel merger |
| `String::concat` | Yes | Usually no | No | Ordered concatenation |
| Verify equal payload on same revision, else throw | Yes on valid data | Yes on valid data | Yes | Deduplication and conflict detection |

**Technical note:** with `double`/`float`, floating-point addition may **not be strictly associative** due to rounding, even though real-number addition is mathematically associative. For money, use `BigDecimal` with a consistent scale/rounding contract; for counts, consider `Math.addExact` and overflow handling rules.

### 4.5. The Hidden-Conflict Trap When Using Only One `toMap`

Consider three records for the same order:

```text
O1/rev1/amount=100
O1/rev1/amount=999     (CONFLICT)
O1/rev2/amount=150
```

If you only run `toMap(Change::key, identity(), maxRevision)`, one execution path may merge `rev1/100` with `rev2/150` **first**, discarding `rev1/100`; afterward `rev1/999` is also discarded by `rev2/150` without **ever** being compared directly against `rev1/100`.

**Correct design when full history checking is required:**

1. Normalize and reject invalid inputs.
2. Group by **`RevisionKey=(OrderKey,revision)`** with a merge requiring identical canonical payloads; same revision with differing payloads must raise a conflict.
3. Once each revision is verified to have **one** canonical content, merge by **`OrderKey`**, selecting the highest revision.
4. From the resolved latest state, filter `PAID`, group, and aggregate.

```mermaid
flowchart TD
    A["Raw changes"] --> B["Normalize/validate"]
    B -->|"Invalid"| Q["REJECTED + audit"]
    B -->|"Valid"| C["toMap(RevisionKey, Change, strictSameRevision)"]
    C -->|"Different payload same revision"| X["CONFLICT / quarantine / block"]
    C -->|"Consistent revisions"| D["toMap(OrderKey, Change, highestRevision)"]
    D --> E["Latest state by order"]
    E --> F["Filter PAID"]
    F --> G["toMap(GroupKey, Stats, Stats::plus)"]
    G --> H["Reconcile / publish"]
```

Do not wrap the entire `collect` in a `try/catch` and casually ignore conflicts. If a conflict exists in source data, decide how to quarantine it and block/emit a preliminary report per contract. **A collector throwing an exception can prevent the entire `collect` from yielding a usable result**; a pipeline needing per-record audited skipping should classify upfront or per window.

## 5. `toMap` and Related Collectors: Picking the Right API

| Problem | Suitable Collector | Warning |
| --- | --- | --- |
| Unique key, duplicate is an error | `toMap(key,value)` | Duplicates throw `IllegalStateException` |
| One current value per key | `toMap(key, value, mergePolicy)` | Revision/conflict rules must be explicit |
| Custom map type / sorted keys | `toMap(key,value,merge,TreeMap::new)` | Key comparator must be consistent |
| Multiple values per key | `groupingBy(key, mapping(..., toList()))` | List memory can be O(N) |
| Sum/count per key | `toMap(key, singletonStats, Stats::plus)` or `groupingBy` | Dedup and numeric precision first |
| Simple monetary sum | `groupingBy(key, reducing(...))` | Must handle null/scale/addition rules |
| Map key to unique value set | `groupingBy(key, mapping(..., toSet()))` | Set equality is its own contract |
| Map needing concurrent updates | `toConcurrentMap(...)` | Must check associativity, ordering, conflicts, side effects |
| Ordered list of entries only | `toList()` then `sorted` | Do not assume maps maintain business order |
| Multi-map with updates/retractions | Revisioned state store/index | Pure batch `toMap` does not replace full streaming state |

### 5.1. When Should You Use `groupingBy`?

Suppose you need to **retain change history**, not only latest state:

```java
Map<OrderKey, List<Change>> history = changes.stream()
    .collect(Collectors.groupingBy(Change::key));
```

You can then inspect records sharing a revision, apply revision rules, and run audit analysis. However, it retains **all** values, taking O(N) memory, making it unsuitable directly for unbounded streaming without retention or a state backend.

If you need **one latest value per key**, `toMap` with a merge function is cleaner when history is not needed after checking. If you need both **conflict detection across all revisions** and **latest state**, two `toMap` stages both validate and select.

### 5.2. What `toMap` Does Not Guarantee Automatically

- Does not normalize timestamps, money, tenant IDs, or Unicode/casing.
- Does not know which delivery is a business duplicate.
- Does not retain source offsets, audit reasons, or versions outside the value.
- Does not guarantee durability across crashes or source replays.
- Does not guarantee the returned Map is thread-safe after collection.
- Cannot make an incorrect merge rule right by choosing `TreeMap`.
- Does not resolve one-to-many joins, event-time windows, or already-published corrections.
- Does not guarantee full source coverage or that no pending records remain.

## 6. Running Dataset: Latest Order State and Total Revenue

A finite source has **20 deliveries**. Each raw change carries `(tenantId,orderId,revision,status,amountVnd,eventTime)`. Rules:

- Tenant/order keys are normalized with `trim`; IDs in the example are case-sensitive as written.
- Revision is a **non-negative** integer. Higher revisions supersede lower revisions; late older arrivals do not regress state.
- A `RevisionKey` has only one canonical payload; identical repeats are duplicate deliveries, while same revision with differing content is a conflict.
- `status` normalizes to `PAID` or `CANCELLED`; `amountVnd` is a non-negative integer in VND.
- `eventTime` parses from offset ISO-8601 into `Instant`; business day uses `Asia/Ho_Chi_Minh`.
- A latest order contributes to revenue only if its **final status is PAID**; `CANCELLED` yields no current revenue.
- Group revenue by `(businessDay,tenantId)` and compute `count/sum` from **latest state**, without summing all revisions.

| # | OrderKey | Rev | Status | Amount VND | Business Day | Meaning |
| ---: | --- | ---: | --- | ---: | --- | --- |
| 1 | T1/O1 | 1 | PAID | 100 | 28/11 | Initial record |
| 2 | T1/O2 | 1 | PAID | 200 | 28/11 | Initial record |
| 3 | T2/O1 | 1 | PAID | 300 | 28/11 | Different tenant |
| 4 | T1/O1 | 2 | PAID | 150 | 29/11 | New revision |
| 5 | T1/O1 | 2 | ` paid ` | 150 | 29/11 | Duplicate rev2, same `Instant` |
| 6 | T1/O2 | 2 | CANCELLED | 200 | 29/11 | Retracts rev1 contribution |
| 7 | T1/O3 | 1 | PAID | 75 | 29/11 | Initial record |
| 8 | T2/O1 | 2 | PAID | 350 | 29/11 | New revision |
| 9 | T2/O2 | 1 | PAID | 120 | 28/11 | Initial record |
| 10 | T2/O2 | 2 | PAID | 130 | 29/11 | New revision |
| 11 | T1/O4 | 1 | PAID | 90 | **28/11** | Latest record of O4 |
| 12 | T1/O4 | 0 | PAID | 80 | **27/11** | Older revision arriving late |
| 13 | T2/O3 | 1 | CANCELLED | 400 | 29/11 | Valid but non-contributing |
| 14 | T1/O5 | 1 | PAID | **-20** | 29/11 | REJECTED: negative amount |
| 15 | T2/O4 | 1 | PAID | 40 | Unparseable | REJECTED: invalid timestamp |
| 16 | T1/O6 | 1 | PAID | 60 | 29/11 | Valid record |
| 17 | T1/O6 | 1 | ` paid ` | 60 | 29/11 | Duplicate same `Instant` |
| 18 | T1/O3 | 2 | PAID | 95 | 29/11 | Replaces rev1/75 |
| 19 | T2/O2 | 3 | CANCELLED | 130 | 29/11 | Retracts all T2/O2 contributions |
| 20 | T2/O5 | 1 | PAID | 500 | **28/11** | Valid record |

### 6.1. Distinct Count Layers

```text
rawDeliveries = 20
invalidRaw = 2
validDeliveries = 18
exactDuplicateRevisionDeliveries = 2
distinctRevisionKeys = 16
distinctOrderKeys = 9
olderNonLatestRevisions = 7
latestPAIDOrders = 6
latestCANCELLEDOrders = 3

20 = 18 + 2
18 = 16 + 2
16 = 9 + 7
9 = 6 + 3
```

**Do not treat 18 valid deliveries as 18 PAID orders**: they include older revisions, redeliveries, and CANCELLED orders. Never filter `status="PAID"` on raw deliveries to compute final totals before resolving latest entity state.

### 6.2. Expected Latest State

| OrderKey | Final Revision | Final Status | Final Amount | Business Day |
| --- | ---: | --- | ---: | --- |
| T1/O1 | 2 | PAID | 150 | 29/11 |
| T1/O2 | 2 | CANCELLED | 200 | 29/11 |
| T1/O3 | 2 | PAID | 95 | 29/11 |
| T1/O4 | 1 | PAID | 90 | 28/11 |
| T1/O6 | 1 | PAID | 60 | 29/11 |
| T2/O1 | 2 | PAID | 350 | 29/11 |
| T2/O2 | 3 | CANCELLED | 130 | 29/11 |
| T2/O3 | 1 | CANCELLED | 400 | 29/11 |
| T2/O5 | 1 | PAID | 500 | 28/11 |

### 6.3. Aggregation from Latest State

| GroupKey (day, tenant) | Latest PAID count | Latest PAID sum VND |
| --- | ---: | ---: |
| 2026-11-28 / T1 | 1 | 90 |
| 2026-11-28 / T2 | 1 | 500 |
| 2026-11-29 / T1 | 3 | 305 |
| 2026-11-29 / T2 | 1 | 350 |
| **Total** | **6** | **1,245** |

This example highlights both merge patterns:

- **By OrderKey:** pick the **highest revision** (having checked same-revision conflicts beforehand), never summing revision amounts.
- **By GroupKey:** sum `Stats(count,sum)` across the **six latest PAID** orders; distinct orders on the same day/tenant must be summed.

## 7. Java 17: Two-Stage `toMap`, Conflict Detection, and Reconciliation

The following self-contained program uses Java 17, `record`, `Collectors.toMap`, `Function.identity`, `TreeMap`, `BigDecimal`, and the Stream API. It demonstrates:

1. **Parsing/normalizing** 20 deliveries into 18 valid records and 2 `REJECTED` records with error codes.
2. **`toMap(RevisionKey, Change, strictSameRevision)`**: retains one canonical payload per revision, accepts 2 exact duplicate deliveries, and detects conflicts.
3. **`toMap(OrderKey, Change, newestRevision)`**: picks the latest revision across 9 orders, **ignoring arrival order**.
4. **`toMap(GroupKey, Stats, Stats::plus, TreeMap::new)`**: aggregates revenue from the 6 latest PAID orders into 4 groups.
5. Testing that two-argument `toMap` **actually throws** on repeated `OrderKey`; injecting a conflicting `RevisionKey` and verifying error detection.
6. Comparing sequential, reversed-input, and parallel-stream runs; asserting golden counters and every group.

**Implementation boundary:** The demo keeps maps and audits in RAM without a Kafka consumer, database transactions, durable checkpoints, or event-time window triggers. `parallelStream` only verifies **collector correctness over a finite set**, not distributed state management.

### 7.1. Complete Source Code

Save as `ToMapMergeDemo.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ToMapMergeDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record Raw(
        int sequence, String tenantId, String orderId,
        int revision, String status, String amountVnd,
        String eventTime
    ) {
        String sourceRef() {
            return "source#" + sequence;
        }
    }

    record OrderKey(String tenantId, String orderId)
            implements Comparable<OrderKey> {
        @Override
        public int compareTo(OrderKey other) {
            int byTenant =
                tenantId.compareTo(other.tenantId);
            return byTenant != 0
                ? byTenant : orderId.compareTo(other.orderId);
        }
    }

    record RevisionKey(OrderKey orderKey, int revision) {}

    record Change(
        OrderKey key, int revision, String status,
        BigDecimal amountVnd, Instant eventTime
    ) {}

    record Parsed(
        String sourceRef, Change change, String errorCode
    ) {
        boolean accepted() {
            return change != null;
        }
    }

    record GroupKey(LocalDate day, String tenantId)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0
                ? byDay : tenantId.compareTo(other.tenantId);
        }
    }

    record Stats(long count, BigDecimal sum) {
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) {
            super(code);
        }
    }

    static final class RevisionConflict extends RuntimeException {
        RevisionConflict(RevisionKey key) {
            super("CONFLICTING_SAME_REVISION:" + key);
        }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Change normalize(Raw raw) {
        String tenant = required(
            raw.tenantId(), "MISSING_TENANT");
        String order = required(
            raw.orderId(), "MISSING_ORDER_ID");
        if (raw.revision() < 0) {
            throw new DataProblem("NEGATIVE_REVISION");
        }
        String status = required(
            raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Example accepts only non-negative integer VND.
        String amountText = required(
            raw.amountVnd(), "MISSING_AMOUNT");
        if (!amountText.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        return new Change(
            new OrderKey(tenant, order), raw.revision(),
            status, amount, time);
    }

    static Parsed parse(Raw raw) {
        try {
            return new Parsed(
                raw.sourceRef(), normalize(raw), null);
        } catch (DataProblem invalid) {
            return new Parsed(
                raw.sourceRef(), null, invalid.getMessage());
        }
    }

    static RevisionKey revisionKey(Change value) {
        return new RevisionKey(value.key(), value.revision());
    }

    // Step 1: same OrderKey + revision MUST have the same payload.
    static Change strictSameRevision(Change a, Change b) {
        if (!revisionKey(a).equals(revisionKey(b))
                || !a.equals(b)) {
            throw new RevisionConflict(revisionKey(a));
        }
        return a; // Idempotent for canonical duplicate deliveries.
    }

    static Map<RevisionKey, Change> byRevision(
            Stream<Change> validChanges) {
        return validChanges.collect(Collectors.toMap(
            ToMapMergeDemo::revisionKey,
            Function.identity(),
            ToMapMergeDemo::strictSameRevision,
            HashMap::new
        ));
    }

    // Step 2: accepts only data verified per revision.
    // Every OrderKey then has at most one payload per rev.
    static Change newestRevision(Change a, Change b) {
        if (!a.key().equals(b.key())) {
            throw new IllegalArgumentException(
                "MERGE_DIFFERENT_ORDERS");
        }
        if (a.revision() > b.revision()) return a;
        if (b.revision() > a.revision()) return b;
        return strictSameRevision(a, b);
    }

    static Map<OrderKey, Change> latestByOrder(
            Stream<Change> distinctRevisions) {
        return distinctRevisions.collect(Collectors.toMap(
            Change::key,
            Function.identity(),
            ToMapMergeDemo::newestRevision,
            TreeMap::new
        ));
    }

    static GroupKey groupOf(Change change) {
        LocalDate day = change.eventTime()
            .atZone(BUSINESS_ZONE).toLocalDate();
        return new GroupKey(day, change.key().tenantId());
    }

    // Step 3: latest PAID orders are independent contributions.
    static Map<GroupKey, Stats> paidGroups(
            Stream<Change> latestStates) {
        return latestStates
            .filter(c -> c.status().equals("PAID"))
            .collect(Collectors.toMap(
                ToMapMergeDemo::groupOf,
                c -> new Stats(1, c.amountVnd()),
                Stats::plus,
                TreeMap::new
            ));
    }

    static long groupCount(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .mapToLong(Stats::count).sum();
    }

    static BigDecimal groupSum(Map<GroupKey, Stats> groups) {
        return groups.values().stream()
            .map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static Raw raw(
            int seq, String tenant, String order, int revision,
            String status, String amount, String eventTime) {
        return new Raw(
            seq, tenant, order, revision,
            status, amount, eventTime);
    }

    static List<Raw> source() {
        return List.of(
            raw(1, "T1", "O1", 1, "PAID", "100",
                "2026-11-28T09:00:00+07:00"),
            raw(2, "T1", "O2", 1, "PAID", "200",
                "2026-11-28T10:00:00+07:00"),
            raw(3, "T2", "O1", 1, "PAID", "300",
                "2026-11-28T11:00:00+07:00"),
            raw(4, "T1", "O1", 2, "PAID", "150",
                "2026-11-29T01:00:00+07:00"),
            // Same Instant as #4; normalized status matches.
            raw(5, "T1", "O1", 2, " paid ", "150",
                "2026-11-28T18:00:00Z"),
            raw(6, "T1", "O2", 2, "CANCELLED", "200",
                "2026-11-29T02:00:00+07:00"),
            raw(7, "T1", "O3", 1, "PAID", "75",
                "2026-11-29T07:00:00+07:00"),
            raw(8, "T2", "O1", 2, "PAID", "350",
                "2026-11-29T09:00:00+07:00"),
            raw(9, "T2", "O2", 1, "PAID", "120",
                "2026-11-28T23:59:00+07:00"),
            raw(10, "T2", "O2", 2, "PAID", "130",
                "2026-11-29T00:01:00+07:00"),
            raw(11, "T1", "O4", 1, "PAID", "90",
                "2026-11-28T15:00:00+07:00"),
            // Rev0 arrives after rev1: must not regress latest state.
            raw(12, "T1", "O4", 0, "PAID", "80",
                "2026-11-27T12:00:00+07:00"),
            raw(13, "T2", "O3", 1, "CANCELLED", "400",
                "2026-11-29T10:00:00+07:00"),
            raw(14, "T1", "O5", 1, "PAID", "-20",
                "2026-11-29T10:10:00+07:00"),
            raw(15, "T2", "O4", 1, "PAID", "40",
                "2026-13-99"),
            raw(16, "T1", "O6", 1, "PAID", "60",
                "2026-11-29T11:00:00+07:00"),
            // Duplicate of #16, same Instant.
            raw(17, "T1", "O6", 1, " paid ", "60",
                "2026-11-29T04:00:00Z"),
            raw(18, "T1", "O3", 2, "PAID", "95",
                "2026-11-29T13:00:00+07:00"),
            raw(19, "T2", "O2", 3, "CANCELLED", "130",
                "2026-11-29T14:00:00+07:00"),
            raw(20, "T2", "O5", 1, "PAID", "500",
                "2026-11-28T21:00:00+07:00")
        );
    }

    static void checkGroup(
            Map<GroupKey, Stats> groups,
            String day, String tenant,
            long expectedCount, String expectedSum) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant);
        Stats result = groups.get(key);
        if (result == null
                || result.count() != expectedCount
                || result.sum().compareTo(
                    new BigDecimal(expectedSum)) != 0) {
            throw new IllegalStateException(
                "GROUP_GOLDEN_MISMATCH:" + key);
        }
    }

    static void checkOrder(
            Map<OrderKey, Change> latest,
            String tenant, String order, int revision,
            String status, String amount) {
        Change actual = latest.get(
            new OrderKey(tenant, order));
        if (actual == null
                || actual.revision() != revision
                || !actual.status().equals(status)
                || actual.amountVnd().compareTo(
                    new BigDecimal(amount)) != 0) {
            throw new IllegalStateException(
                "ORDER_GOLDEN_MISMATCH:"
                    + tenant + "/" + order);
        }
    }

    // Independent oracle over each order's List, after all revisions
    // are verified consistent. Does not call newestRevision.
    static Map<OrderKey, Change> fullSortOracle(
            Map<RevisionKey, Change> byRev) {
        Map<OrderKey, List<Change>> grouped =
            byRev.values().stream()
                .collect(Collectors.groupingBy(Change::key));
        Map<OrderKey, Change> baseline = new TreeMap<>();
        for (Map.Entry<OrderKey, List<Change>> item
                : grouped.entrySet()) {
            Change newest = item.getValue().stream()
                .max(Comparator.comparingInt(
                    Change::revision))
                .orElseThrow();
            baseline.put(item.getKey(), newest);
        }
        return baseline;
    }

    static void checkExpectedFailures(
            List<Change> validChanges,
            Map<RevisionKey, Change> byRev) {
        boolean defaultDuplicateFailed = false;
        try {
            // No merge function: duplicate OrderKey is an error.
            validChanges.stream().collect(Collectors.toMap(
                Change::key, Function.identity()));
        } catch (IllegalStateException duplicate) {
            defaultDuplicateFailed = true;
        }
        if (!defaultDuplicateFailed) {
            throw new IllegalStateException(
                "DEFAULT_TOMAP_SHOULD_FAIL");
        }

        Change original = byRev.get(new RevisionKey(
            new OrderKey("T1", "O1"), 2));
        if (original == null) {
            throw new IllegalStateException(
                "MISSING_CONFLICT_TEST_SOURCE");
        }
        Change conflicting = new Change(
            original.key(), original.revision(),
            original.status(), new BigDecimal("999"),
            original.eventTime());
        List<Change> broken = new ArrayList<>(validChanges);
        broken.add(conflicting);

        boolean conflictDetected = false;
        try {
            byRevision(broken.stream());
        } catch (RevisionConflict conflict) {
            conflictDetected = true;
        }
        if (!conflictDetected) {
            throw new IllegalStateException(
                "REVISION_CONFLICT_SHOULD_FAIL");
        }
        System.out.println(
            "DEFAULT_TOMAP_DUPLICATE=THROWS_EXPECTED");
        System.out.println(
            "SAME_REVISION_CONFLICT=DETECTED_EXPECTED");
    }

    static void checkDeterministic(
            List<Change> valid,
            Map<RevisionKey, Change> expectedRevision,
            Map<OrderKey, Change> expectedLatest,
            Map<GroupKey, Stats> expectedGroups) {
        List<Change> reversed = new ArrayList<>(valid);
        Collections.reverse(reversed);

        Map<RevisionKey, Change> reverseRevision =
            byRevision(reversed.stream());
        Map<OrderKey, Change> reverseLatest =
            latestByOrder(reverseRevision.values().stream());
        Map<GroupKey, Stats> reverseGroups =
            paidGroups(reverseLatest.values().stream());

        Map<RevisionKey, Change> parallelRevision =
            byRevision(valid.parallelStream());
        Map<OrderKey, Change> parallelLatest =
            latestByOrder(
                parallelRevision.values().parallelStream());
        Map<GroupKey, Stats> parallelGroups =
            paidGroups(parallelLatest.values().parallelStream());

        if (!expectedRevision.equals(reverseRevision)
                || !expectedRevision.equals(parallelRevision)
                || !expectedLatest.equals(reverseLatest)
                || !expectedLatest.equals(parallelLatest)
                || !expectedGroups.equals(reverseGroups)
                || !expectedGroups.equals(parallelGroups)) {
            throw new IllegalStateException(
                "ORDER_OR_PARALLEL_MISMATCH");
        }
        System.out.println("REVERSE_AND_PARALLEL=PASS");
    }

    static void checkGolden(
            List<Raw> source, List<Parsed> parsed,
            List<Change> valid,
            Map<RevisionKey, Change> byRev,
            Map<OrderKey, Change> latest,
            Map<GroupKey, Stats> groups) {
        long rejected = parsed.stream()
            .filter(p -> !p.accepted()).count();
        long paid = latest.values().stream()
            .filter(c -> c.status().equals("PAID")).count();
        long cancelled = latest.values().stream()
            .filter(c -> c.status().equals("CANCELLED")).count();

        if (source.size() != 20
                || parsed.size() != source.size()
                || valid.size() != 18
                || rejected != 2
                || byRev.size() != 16
                || latest.size() != 9
                || valid.size() - byRev.size() != 2
                || byRev.size() - latest.size() != 7
                || paid != 6 || cancelled != 3
                || groups.size() != 4
                || groupCount(groups) != 6
                || groupSum(groups).compareTo(
                    new BigDecimal("1245")) != 0) {
            throw new IllegalStateException(
                "COUNTER_GOLDEN_MISMATCH");
        }

        checkOrder(latest, "T1", "O1", 2, "PAID", "150");
        checkOrder(latest, "T1", "O2", 2, "CANCELLED", "200");
        checkOrder(latest, "T1", "O3", 2, "PAID", "95");
        checkOrder(latest, "T1", "O4", 1, "PAID", "90");
        checkOrder(latest, "T1", "O6", 1, "PAID", "60");
        checkOrder(latest, "T2", "O1", 2, "PAID", "350");
        checkOrder(latest, "T2", "O2", 3, "CANCELLED", "130");
        checkOrder(latest, "T2", "O3", 1, "CANCELLED", "400");
        checkOrder(latest, "T2", "O5", 1, "PAID", "500");

        checkGroup(groups, "2026-11-28", "T1", 1, "90");
        checkGroup(groups, "2026-11-28", "T2", 1, "500");
        checkGroup(groups, "2026-11-29", "T1", 3, "305");
        checkGroup(groups, "2026-11-29", "T2", 1, "350");

        if (!latest.equals(fullSortOracle(byRev))) {
            throw new IllegalStateException(
                "LATEST_STATE_ORACLE_MISMATCH");
        }
    }

    public static void main(String[] args) {
        List<Raw> input = source();
        List<Parsed> parsed = input.stream()
            .map(ToMapMergeDemo::parse)
            .toList();
        List<Change> valid = parsed.stream()
            .map(Parsed::change)
            .filter(Objects::nonNull)
            .toList();

        Map<RevisionKey, Change> byRev =
            byRevision(valid.stream());
        Map<OrderKey, Change> latest =
            latestByOrder(byRev.values().stream());
        Map<GroupKey, Stats> groups =
            paidGroups(latest.values().stream());

        checkGolden(input, parsed, valid, byRev, latest, groups);
        checkExpectedFailures(valid, byRev);
        checkDeterministic(valid, byRev, latest, groups);

        System.out.printf(
            "RAW=%d VALID=%d REJECTED=%d"
            + " SAME_REVISION_DUPLICATES=%d"
            + " DISTINCT_REVISIONS=%d%n",
            input.size(), valid.size(),
            parsed.stream()
                .filter(p -> !p.accepted()).count(),
            valid.size() - byRev.size(), byRev.size());
        System.out.printf(
            "LATEST_ORDERS=%d PAID=%d CANCELLED=%d%n",
            latest.size(),
            latest.values().stream()
                .filter(c -> c.status().equals("PAID"))
                .count(),
            latest.values().stream()
                .filter(c -> c.status().equals("CANCELLED"))
                .count());
        groups.forEach((key, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(), stats.count(),
                stats.sum().toPlainString()));
        System.out.printf(
            "TOTAL_COUNT=%d TOTAL_AMOUNT=%s%n",
            groupCount(groups), groupSum(groups).toPlainString());
        System.out.println("GOLDEN_RECONCILIATION=PASS");
    }
}
```

### 7.2. Running and Expected Output

In a Java 17 environment, save the `public class` above under its exact filename and run:

```text
javac ToMapMergeDemo.java
java ToMapMergeDemo
```

```text
DEFAULT_TOMAP_DUPLICATE=THROWS_EXPECTED
SAME_REVISION_CONFLICT=DETECTED_EXPECTED
REVERSE_AND_PARALLEL=PASS
RAW=20 VALID=18 REJECTED=2 SAME_REVISION_DUPLICATES=2 DISTINCT_REVISIONS=16
LATEST_ORDERS=9 PAID=6 CANCELLED=3
2026-11-28 | T1 | count=1 sum=90 VND
2026-11-28 | T2 | count=1 sum=500 VND
2026-11-29 | T1 | count=3 sum=305 VND
2026-11-29 | T2 | count=1 sum=350 VND
TOTAL_COUNT=6 TOTAL_AMOUNT=1245
GOLDEN_RECONCILIATION=PASS
```

### 7.3. Key Takeaways in the Code

- `Parsed` separates **REJECTED records due to parse/validation** from `Change` records meeting the contract to enter the collector. In real applications, persist audit/quarantine records before advancing source progress.
- `strictSameRevision` compares all canonical fields of the same revision. Pairs `#4/#5` and `#16/#17` differ in raw text yet normalize to **equal `Change` objects**, so only one revision value is kept.
- `newestRevision` never uses `eventTime` or arrival order as revision order. `O4/rev0` arriving after `O4/rev1` still does not regress state.
- `TreeMap::new` orders output deterministically by `GroupKey` without altering data merge rules.
- `paidGroups` receives only **latest state** `PAID`, so cancelled `T1/O2` and `T2/O2` contribute no revenue.
- `checkDeterministic` reverses the input and runs parallel streams to verify **order independence** on the valid dataset. It is neither a multi-core benchmark nor an infrastructure fault test.
- `checkExpectedFailures` proves default `toMap` **fails on duplicate keys** and the strict merger **detects differing payloads on the same revision**.

### 7.4. Intentional Limitations

1. To keep verification straightforward, data resides in a finite `List`; `Map` and audit structures live in RAM with no durable checkpoints, broker, or database transactions.
2. `byRevision` keeps **every revision** rather than only latest orders, so memory is O(R) where R is distinct `RevisionKey`s in scope; do not use this pattern unchanged on unbounded streams without retention/compaction.
3. The demo **blocks on revision conflicts** instead of arbitrarily picking a winner; production needs quarantine, alerts, an authoritative reconciliation source, and replay to continue processing other data.
4. The "7 historical revisions" counter is a **classification made after knowing latest state at cutoff**, not a real-time count of stale arrivals.
5. `TreeMap` and `HashMap` do not allow safe concurrent mutation of the same Map instance across threads. Parallel collection here works via collector merging of intermediate maps, which does not make direct concurrent updates to a single Map safe.
6. The example omits `sourceRef` from `Change` to compare canonical payloads; production should track lineage/audit separately or carry source identifiers without including **delivery `sourceRef`** in **logical revision** equality.
7. `Collectors.toMap` solves **recomputing a snapshot from source**; it does not emit corrections/retractions to a sink when latest state changes across micro-batches.

## 8. When to Use `toMap`, `Map.merge`, or `groupingBy`?

Both `Collectors.toMap` and `Map.merge` operate on values sharing a key, yet they serve **different operational roles**:

- `Collectors.toMap` is a collector building a map **from a Stream** under a merge policy, suited for **finite batches/snapshots** and Collection pipelines.
- `Map.merge(key, value, remappingFunction)` is a method updating **an existing map** step by step; useful in sequential loops or local state.
- `Collectors.groupingBy` groups records and can retain all values or apply a downstream collector like `counting`, `mapping`, `reducing`, or `summingLong`.

### 8.1. Same Computation, Two Ways to Write It

```java
// Approach 1: Stream + toMap.
Map<String, Long> countByStatus = statuses.stream()
    .collect(Collectors.toMap(
        Function.identity(),
        status -> 1L,
        Long::sum
    ));

// Approach 2: for-loop + Map.merge.
Map<String, Long> countByStatus2 = new HashMap<>();
for (String status : statuses) {
    countByStatus2.merge(status, 1L, Long::sum);
}
```

In both approaches, repeated statuses are **valid multiple contributions** to a counter, so summing is right. If statuses were revisions and each key needed only its latest state, you would use a revision rule rather than summing unrelated counts.

### 8.2. `Map.merge` Is Not a Multi-Field Transaction Either

In stateful streaming:

```text
latestOrderByKey
groupCountByKey
groupSumByKey
sourceOffset
```

A single revision may require **retracting** an old contribution from group A, **adding** a new contribution to group B, and updating latest state and source progress. Even if each `Map.merge` looks right individually, multiple updates across **multiple maps** are not atomic. A mid-flight crash can leave revenue under- or over-counted.

Therefore, in real stateful streaming:

- Assign a single owner/partition by `OrderKey` or a consistent protocol;
- Compute **state transitions** and `-old/+new` deltas;
- Persist state, checkpoints, and side effects using transactions, changelogs, or idempotency;
- Never assume `ConcurrentHashMap.merge` makes an entire sequence of multi-map updates atomic.

### 8.3. `groupingBy` Does Not Replace Deduplication

```java
Map<OrderKey, List<Change>> changesByOrder =
    validChanges.stream()
        .collect(Collectors.groupingBy(Change::key));
```

An `OrderKey` list may contain `rev1`, `rev2`, a redelivery of `rev2`, and a conflicting `rev1`. `groupingBy` merely **gathers them together** without deciding which is latest, duplicate, or invalid.

If you need **a historical list for auditing**, it fits, at higher memory cost. If you need **one latest value per key**, the two-stage `toMap` pattern can shed history once verified.

### 8.4. `toConcurrentMap` Is Not Simply a "Faster toMap"

`Collectors.toConcurrentMap` collects into a `ConcurrentMap` with similar merge overloads. However:

- A concurrent collector generally **does not preserve encounter order** for an algorithm picking "last" by input position.
- The merge function must be safe when invoked across concurrent data interactions; avoid side effects and external state.
- Results intended to be schedule-independent must use merge functions that are associative and commutative in **output semantics**.
- `ConcurrentMap` provides neither durable state, sink transactions, nor ordered revision processing.
- With few keys and one very hot key, contention can make concurrent collection slower than local collect + merge.

For financial amounts, ensuring accurate, non-duplicated sums comes down to **logical identity, revisions, contribution scope, and idempotency**, not merely switching to a concurrent collection.

## 9. Duplicates, Conflicts, and Null Keys: Often-Overlooked Details

### 9.1. `equals` and `hashCode` Define "Same Key"

Two key objects may print identically yet fail equality if a class implements equality improperly. Conversely, a `record` key compares every component:

```java
record OrderKey(String tenantId, String orderId) {}

new OrderKey("T1", "O1")
    .equals(new OrderKey("T1", "O1")); // true

new OrderKey("T1", "O1")
    .equals(new OrderKey("T2", "O1")); // false
```

Identity normalization must be consistent: if tenant IDs are **case-insensitive** per contract, canonicalize before creating keys. If IDs are **case-sensitive**, do not lowercase them. If you use a **mutable** key object and change a field affecting `hashCode` after inserting into a `HashMap`, lookups will break.

### 9.2. `TreeMap` Also Needs Consistent Key Ordering

`TreeMap` uses `compareTo` or a comparator to determine key equivalence. If a comparator returns 0 for two keys that **differ under `equals`**, `TreeMap` treats them as the same key and merges them unexpectedly.

Wrong example:

```java
Comparator<OrderKey> wrong =
    Comparator.comparing(OrderKey::orderId);

// T1/O1 and T2/O1 share orderId;
// TreeMap with this comparator treats them as the same key.
```

Compare **all identity components**, or use a consistent natural ordering such as `OrderKey.compareTo` in the demo.

### 9.3. A `null` Key Is Not a Business Key

Do not turn a record missing `tenantId` into `new OrderKey("UNKNOWN",orderId)` unless the contract permits it: multiple malformed records would be **merged into one "unknown customer."** If a key field is missing, route the record to **REJECTED** or **PENDING** per cause; use `toMap` only once a valid identity exists.

`HashMap` supports one null key at the Map API level, yet relying on null keys across collectors or Map suppliers is **non-portable** and lacks business safety. Standard natural-order `TreeMap` rejects null keys. Normalizing and validating input before `collect` eliminates this ambiguity.

### 9.4. Side Effects Inside the Merge Function

Avoid:

```java
// Unsafe/unpredictable during parallel collect.
(a, b) -> {
    duplicateCount++;       // shared mutable side effect
    externalDb.update(a);   // DB call during merge
    return a;
}
```

A merge function may be invoked:

- When inserting into a temporary map for a Stream split;
- When combining intermediate maps;
- In counts and orders unrelated to business event sequence;
- Again in full if a job restarts.

If you need duplicate/conflict counts across **every delivery** for audit, classify explicitly during parsing with `sourceRef` or use a dedicated state machine. `toMap` builds **merged results**, not a reliable side-effect sink.

### 9.5. Do Not Hide Conflicts by Picking the "Best" Entry Incorrectly

Suppose two entries share the same revision:

```text
T1/O1 rev=2 amount=150
T1/O1 rev=2 amount=999
```

Picking `max(amount)` and calling 999 "latest" can be severely wrong. Equal revisions give **no business basis for treating 999 as newer**. The proper contract records a conflict and requests a corrected revision from upstream, or follows an audited resolution procedure.

## 10. Finite Batch: From Snapshot to Published Output

In batch processing, the source is a fixed set of files, tables, or a source offset vector. A pipeline can run:

```text
Input snapshot S
  -> normalize/validate
  -> by RevisionKey (dedup + conflict check)
  -> by OrderKey (highest revision)
  -> join reference snapshot (if needed)
  -> filter PAID
  -> toMap(GroupKey, Stats, Stats::plus)
  -> compare with full recompute/golden dataset
  -> stage manifest / publish outputVersion
```

### 10.1. Why Lock Down Input Scope?

If the baseline reads up to:

```text
p0 nextOffset=100
p1 nextOffset=200
```

while the candidate reads only up to `p1 nextOffset=190`, the two latest-state maps can differ because the candidate **has not received newer revisions on p1**. Do not blame `toMap` when two runs lack **identical source snapshots/offset vectors, schemas, rule versions, reference snapshots, and timezones**.

A valid batch snapshot should verify:

- No missing or duplicated offsets within the locked range per partition or file/chunk manifest;
- Invalid raw inputs fully classified and required quarantine/audit records persisted;
- Conflicts handled per policy before labeling output `FINAL`;
- Duplicate deliveries creating no extra logical effects;
- Latest entity states and aggregates matching the reference source;
- No mandatory `PENDING` items remaining prior to publication.

### 10.2. Do Not Turn Collection into Silent Bad-Data Dropping

If a record fails parsing before the collector—e.g., 20 raw records with 2 invalid as in our sample—the latest-state output must report the accounting:

```text
sourceDeliveries=20
validDeliveries=18
rejected=2
distinctRevisionKeys=16
latestOrders=9
latestPaid=6
totalVnd=1245
```

These metrics are **semantically distinct** and cannot be derived solely from `map.size()`. When publishing a report, publish **the processed scope and decisions**, not merely a final `Map`.

## 11. Streaming: Collectors Do Not Replace Incremental State

In a finite batch, you can gather the entire changelog and recompute latest state using two `toMap` passes. In a **continuous stream**, rather than re-collecting all history every second, systems maintain keyed state:

```text
latestState[OrderKey]
seenRevisionPayload[RevisionKey] or equivalent conflict checker
aggregate[GroupKey] / window state
source checkpoint/offset vector
output version + idempotency
```

The business goal remains identical—latest state by revision—but **when state updates**, **duplicate handling**, and **retracting old contributions** must be explicit.

### 11.1. You Cannot Simply Add New `toMap` Results onto Old Totals

Consider `T1/O1`:

```text
Before micro-batch:
  latest = rev1 PAID 100, day=28/11
  aggregate(day=28,T1) contributed +1,+100

New micro-batch receives:
  rev2 PAID 150, day=29/11
```

If you merely run `toMap` over the `rev2` micro-batch and apply `Stats::plus` to the existing aggregate:

```text
day=28,T1 still has +1,+100
day=29,T1 adds +1,+150
=> the same order is counted twice
```

Instead, perform a state transition:

```text
old = latestByOrder[T1/O1]     // rev1 PAID 100 day 28
incoming = rev2 PAID 150 day 29

if incoming.rev > old.rev:
    retract old contribution:
        day28/T1: count -= 1, sum -= 100
    apply new contribution:
        day29/T1: count += 1, sum += 150
    latestByOrder[T1/O1] = incoming
```

If `rev2` transitions to `CANCELLED`, retract the old contribution without adding a new `PAID` one. If `rev2` updates only amount `100→150` within the **same group**, you can apply a net `+50` delta while keeping `count` unchanged. If day or segment changes, **two group keys** must be updated.

**These transitions must remain consistent across retries and crashes.** `Collectors.toMap` neither keeps old state, coordinates deltas, nor emits changelogs.

### 11.2. Tied Revisions and Out-of-Order Arrivals

In streaming, `rev5` may arrive **before** `rev4` due to partitioning or retries. When the contract applies latest-by-version:

- `Rev5` becomes latest state;
- Later-arriving `rev4` is recognized as **stale** relative to current latest;
- Yet a conflicting payload for `rev4` may still need investigation if the contract requires full historical consistency;
- Do not treat `rev4` as "invalid" solely because it arrived late;
- If revisions must be **contiguous** with no gaps (`rev3→rev4→rev5`), you may need a `PENDING_GAP` hold to avoid applying `rev5` prematurely.

**Max revision** answers "which record has the highest version number," not whether all intermediate revisions were seen. When business rules depend on individual state-transition deltas, a missing `rev4` can matter even though `rev5` has a higher number.

### 11.3. State TTL and Replayability

Two key maps can grow unboundedly:

```text
seenRevisionPayload: orders × revisions
latestByOrder: active orders retained
```

If the source can replay data from 7 days ago, expiring dedup state after 1 hour can cause a duplicate to look like a new event. To bound RAM while staying replay-safe:

- Persist state in a durable backend with TTL/compaction aligned to retention/contract;
- Attach versions/watermarks/source cutoffs to know when a revision can be evicted;
- Retain full rebuild capability from authoritative source data if historical conflicts need investigation;
- Define an explicit policy for duplicates arriving past TTL rather than silently treating them as new transactions.

**A huge Map inside one JVM is not an infinite changelog solution.** Controlling cardinality is part of data pipeline design.

### 11.4. Event Time and Time Windows

A payment with `eventTime=10:07` is processed at `10:20` due to a slow 503 dependency. With 10-minute windows sliding every 5 minutes, the event can belong to:

```text
[10:00,10:10)
[10:05,10:15)
```

If `toMap(GroupKey,Stats,Stats::plus)` uses `processingTime` instead of `eventTime`, both windows can be misassigned. If a window has already emitted `FINAL` and a valid new revision arrives, follow the allowed-lateness/correction policy:

1. Determine the **old window memberships** of the previous latest state;
2. Retract old contributions from those windows;
3. Compute new memberships from the **event time** of the new revision;
4. Apply new contributions;
5. Publish an output version/correction so downstream does not double-count.

With sliding windows, one logical PAID event contributes **once per window it belongs to**. `sum(window.count)` can exceed the number of logical PAID events; that is not necessarily duplication.

### 11.5. Watermarks Do Not Fix a Broken Merge

Watermarks let an engine track **event-time** progress given source assumptions and lateness policies. They do **not** solve:

- Same-revision payload conflicts;
- Missing identity or source offset;
- Double-counted amounts from retries;
- Missing reference dimensions;
- Concurrent conflicting updates to the same state.

Distinguish whether a **window is ready to close** from whether **inputs were merged accurately**.

## 12. Distributed Processing: Co-Keying, Ownership, and Merging Partials

### 12.1. Partitioning by the Appropriate Key

If latest state is keyed by `(tenantId,orderId)`, all revisions of the same order must reach the same **logical owner/state**, or use a shared-state protocol that guarantees correctness:

```mermaid
flowchart LR
    S["Source partitions"] --> N["Normalize / validate"]
    N --> R["Repartition by OrderKey"]
    R --> W0["Worker 0: latest order state"]
    R --> W1["Worker 1: latest order state"]
    R --> W2["Worker 2: latest order state"]
    W0 --> D["PAID contributions / correction deltas"]
    W1 --> D
    W2 --> D
    D --> G["Repartition / merge by GroupKey"]
    G --> O["Output / publication"]
```

Sources may be partitioned by source offset, event ID, or tenant; **source partitioning and state partitioning need not match**. If one order splits across two owners because event IDs differ, two separate maps can both think their copy is latest and emit two contributions.

### 12.2. Local `toMap` + Global Merge

Suppose workers process **the same source snapshot** and see:

```text
Worker A: T1/O1 rev1=100
Worker B: T1/O1 rev2=150
```

If each worker computes a local `Map<OrderKey,Change>` and a coordinator merges them using **the same `newestRevision`**, global latest can be right **provided all revision-key conflicts were checked beforehand** and source coverage is complete.

However, if an older revision has a conflict:

```text
Worker A: T1/O1 rev1=100 and rev2=150
Worker B: T1/O1 rev1=999
```

and Worker A emits only **local latest `rev2=150`**, the coordinator may **never see** `rev1=100` to compare with `rev1=999`. Thus computing "local latest" before checking **all `RevisionKey`s** can mask errors.

Safe design:

- First shuffle or reduce by **`RevisionKey`**, verifying every logical revision has one consistent canonical payload.
- Then reduce by **`OrderKey`** to pick max revision, allowing partial merges without hiding unchecked conflicts.
- Finally compute group contributions, merge by `GroupKey`, and publish after verifying full source/partial coverage.

### 12.3. Merging Sum Partials Without Idempotency Double-Counts

Two workers emit partials:

```text
p0 / group G: count=2,sum=150
p1 / group G: count=3,sum=275

correct merge: count=5,sum=425
```

If `p1` times out and resends the same logical partial, a coordinator merging twice produces:

```text
count=2+3+3=8
sum=150+275+275=700
```

`Stats::plus` is completely right mathematically, yet the **partial input was duplicated**. Identify partials via:

```text
logicalPartialId = (sourceSnapshot, partition,
                    startOffset, endOffset,
                    groupKey, ruleVersion)
attemptId        = ID of the attempt writing the partial
commitStatus     = STAGED | COMMITTED | ABORTED
```

Only one **winning committed attempt** contributes to the total, backed by proper checkpoint/source progress and sink idempotency. Never use `attemptId` as business identity when retrying the same logical partial.

### 12.4. Choosing a Map Type Does Not Create a Distributed Transaction

`TreeMap::new` orders iteration inside the JVM; `ConcurrentHashMap` supports concurrent access in one process per its API contract; `Collectors.toConcurrentMap` collects concurrently. None of these provides:

- **Durable key ownership** across worker crashes;
- Rebalance/fencing between old and new owners;
- Atomic source-state-sink checkpoints;
- Cross-worker or cross-partition deduplication;
- Atomic publication of multiple output files/tables;
- Source replay beyond retention limits.

Those require brokers, state backends, metadata stores, and explicit operational protocols.

### 12.5. Do Not Equate Arrival Order with Business Order

Running `Collectors.toMap(...,(a,b)->b)` on each worker picks "last arrived at worker," and the coordinator picks "last arrived at coordinator." There is no **global order** when multiple partitions write concurrently unless the system defines and enforces one. Use business `revision`/`logical sequence`, resolve ties/conflicts, and verify full source coverage before picking latest.

## 13. Performance, Memory, and Backpressure

### 13.1. How Much Data Does `toMap` Hold?

With N input records and U distinct keys, the collector returns a Map of **U entries**. Runtime typically depends on:

- Key hashing/equality/comparator cost;
- Value creation and duplicate merging cost;
- Key count, hash bucket collisions, object sizes;
- Hot-key distribution, memory load, and GC behavior;
- Under parallelism, allocation and merging of temporary maps.

With `HashMap` under good hashing, lookup/insert averages near O(1); `TreeMap` with sorted keys typically runs O(log U) per operation. These estimates exclude **source I/O, parsing, database joins, checkpoints**, and sink latency.

In this lesson's two-stage program:

```text
R = count of distinct RevisionKeys
U = count of distinct OrderKeys
G = count of GroupKeys for latest PAID

byRevision entries = R
latestByOrder entries = U
paidGroups entries = G

additional collection state ~ O(R + U + G)
```

For the 20-delivery dataset: `R=16`, `U=9`, `G=4`. These are **logical object counts**, not actual bytes: `String`, `BigDecimal`, map nodes, `Instant`, and allocator overhead all consume RAM. `parsed` and `valid` in the demo also keep input lists for reconciliation; production streaming needs different state/retention design.

### 13.2. One Million Keys Is a Different Problem from One Hot Key

| Distribution | Symptom | Mitigation |
| --- | --- | --- |
| **Many unique keys** | Map cardinality grows, heap/GC and checkpoints bloat | TTL/state store/sharding/compaction |
| **One super-hot key** | Heavy revisions/events hit one owner | Per-key ordering/ownership, reduce side effects, backpressure |
| **Many duplicates per key** | Constant merging, large audit/dedup state | Early dedup, reason-coded metrics, proper retention |
| **Many GroupKeys** | `paidGroups` consumes RAM | Partition/spill/scoped aggregation |
| **Fanout join** | One input record produces many same-group values | Check join cardinality prior to merge |
| **Excessive parallelism** | Many temporary maps and combiners burn CPU/memory | Benchmark, cap parallelism/task slots |
| **Slow sink** | Staging and queues back up | Backpressure/durable backlog instead of blindly adding threads |

You cannot look only at `Map.size()` to conclude merging is right or resources are safe. Two million events for one key yield `latestByOrder.size()==1`, yet queues, audits, or historical state may be enormous.

### 13.3. Backpressure and Retries

Suppose the source emits 12,000 records/s while the sink completes the equivalent of 8,000 records/s:

```text
backlogGrowth = 12,000 - 8,000 = 4,000 records/s
after 60 seconds ≈ 240,000 unfinished records
```

Switching to `toMap` over another grouping algorithm **does not raise sink capacity**. You need:

- Bounded in-flight records/bytes without unbounded futures or task queues;
- Pull/push source throttling per contract, keeping required records in durable logs/inboxes;
- Budgeted retries with backoff + jitter, avoiding amplifying 503/429 outages;
- State store/heap/GC quotas and sufficiently fast checkpoints;
- Durable persistence of pending/quarantine decisions before advancing source offsets;
- Verification that source retention covers replay/backfill after failures.

**Never ACK the source early while holding only an in-RAM result map** if the contract forbids losing transactions. On a crash between ACK and sink, records are lost even if `toMap` has zero duplicates.

### 13.4. Streaming State Must Not Be Mutated via Side Effects Inside a Collector

Code like:

```java
changes.parallelStream().collect(Collectors.toMap(
    Change::key,
    Function.identity(),
    (left, right) -> {
        database.incrementTotal(right.amountVnd());
        return newestRevision(left, right);
    }
));
```

does not guarantee "one effect per change." How many times the merger runs depends on combining; adding another revision can invoke merges again on intermediate results. Performing I/O or updating global mutable state inside a merge breaks retries/reconciliation and leaves partial corruption if collection fails midway.

Instead, **collect pure state/decisions** and execute side effects by logical identity with transactions/idempotency, or use a keyed state machine for long-lived streams.

## 14. Result Guarantees and Output Publication After `toMap`

A successfully constructed `Map` can still be wrong regarding source scope. Suppose `T1/O1` `rev2` was lost due to an overly eager offset commit: `toMap` still returns `T1/O1/rev1=100` without exception, whereas the true latest across the full source is `rev2=150`.

**Collector correctness** is distinct from **end-to-end completeness**.

### 14.1. Recommended Reconciliation Layers

| Layer | Invariant |
| --- | --- |
| **Raw/source** | Source locked to snapshot/partition offset vector; no gaps |
| **Parse** | `raw = valid + rejected`, reason and `sourceRef` for invalids |
| **Revision identity** | `valid deliveries = distinct revisions + exact duplicate deliveries`, no unresolved conflicts |
| **Order state** | Every `OrderKey` holds latest revision per rules, no regression |
| **Eligibility** | `latest orders = PAID + CANCELLED` (per example enum) |
| **Aggregate** | `sum(GroupStats.count) = latest PAID count` |
| **Amount** | `BigDecimal` sum across **all GroupKeys** matches recomputed source |
| **Audit** | Duplicates, stales, rejects, conflicts, and pendings stored per contract |
| **Output** | Snapshot/manifest/checksum and source/rule/reference versions align |
| **Publication** | Never mark `FINAL` with missing sources or unresolved mandatory pendings |

For the example:

```text
raw=20
valid=18, rejected=2
distinctRevisionKeys=16, duplicateDeliveries=2
latestOrderKeys=9, nonLatestRevisions=7
latestPAID=6, latestCANCELLED=3
groupCountSum=6, groupAmountSum=1245
```

If `groupAmountSum` equals `1,245` while `T1/day29` is over by 50 and `T2/day29` is short by 50, **the global total still matches**. Compare **the set of GroupKeys, counts, and sums per key**, not merely a single grand total.

### 14.2. Reconciling Against a Full Rebuild

One batch verification workflow:

1. Record the locked source snapshot or offset vector plus rule/reference versions.
2. Run branch A using the two-stage `toMap` pipeline from this lesson.
3. Run an **independent** branch B using `groupingBy(RevisionKey)` to detect conflicts, then `groupingBy(OrderKey)` picking highest revision from the list, and finally group/sum.
4. Compare latest state for **every OrderKey** and `Stats` for **every GroupKey**.
5. On mismatch, emit an audit mismatch and block `FINAL` publication.

In Section 7's demo, `fullSortOracle` verifies latest state via list grouping and max revision, while golden assertions check group values. Both branches can still share a bug if input normalization uses the wrong timezone or schema; critical systems should also include **golden datasets and independent reference queries**.

### 14.3. Conditional Publication

A snapshot composed of multiple output files/partitions should pass through:

```text
source cutoff
   -> normalize/validate
   -> strict RevisionKey merge
   -> latest OrderKey merge
   -> group aggregates
   -> stage immutable output
   -> coverage / counts / GroupKey / checksum checks
   -> manifest VALIDATED
   -> CAS/transaction publish currentVersion
```

Never let dashboards read directly from in-progress maps or staging; after publication, readers pin a consistent output version. If pointer-swapping times out, inspect **manifest/version identity** and retry conditionally rather than blindly overwriting a newer version.

### 14.4. Changelog Output vs. Snapshot Output

If the pipeline emits a **final snapshot** of the 20 deliveries, the total is 1,245 VND. If it emits **changelog deltas**, output contains multiple effects:

```text
T1/O1 rev1 -> +100 day28/T1
T1/O1 rev2 -> -100 day28/T1, +150 day29/T1
T1/O2 rev1 -> +200 day28/T1
T1/O2 rev2 -> -200 day28/T1 (CANCELLED)
...
```

**Do not sum all delta rows as independent transactions** or mix them with snapshots. The output contract must declare `SNAPSHOT`, `UPSERT`, or `DELTA/RETRACTION`, along with output version, idempotency key, and state scope.

### 14.5. Handling Unresolved Conflicts

A same-revision conflict must never be masked with `(a,b)->b` before publishing revenue. The system can:

- **BLOCK** the entire snapshot if full source completeness is required;
- Route **CONFLICT** records to durable quarantine and emit a `PRELIMINARY` report if allowed by contract;
- Request upstream to issue a **new revision with valid identity** or fix the source snapshot under audit;
- Recompute and publish a new output version once resolved.

"Retrying a conflict" with the same payload and rules **cannot resolve** two contradictory definitions. Conversely, a `503` from a lookup service is a **transient error** requiring pending/retry, never to be treated as a nonexistent reference key.

## 15. Testing Merge Functions Before Optimizing

A collector may pass with 3 records on a dev laptop yet fail on millions of changes or when switched to parallel execution. Test **invariants**, **algebraic properties**, and **business semantics**.

### 15.1. Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| No duplicate keys | `toMap(key,value)` builds map normally |
| Duplicate key in two-arg form | Throws `IllegalStateException`, never drops silently |
| Same `RevisionKey`, equal canonical payload | Single revision value kept, duplicate counted |
| Same `RevisionKey`, differing amount/status/time | `CONFLICT`, does not pick by arrival |
| Newer rev arrives before older rev | Max revision retained |
| Older rev arrives after newer rev | Latest state does not regress |
| Same `orderId` across two tenants | Two independent `OrderKey`s |
| Raw event with bad money/time/status | `REJECTED` before `toMap` |
| Map key missing tenant | `REJECTED/PENDING` per contract, never grouped into arbitrary `"UNKNOWN"` |
| Two PAID orders sharing `GroupKey` | `Stats::plus` adds count/sum of both |
| Same logical PAID event resent | Revenue not counted twice |
| PAID rev1 → PAID rev2 | Uses latest rev2, does not add rev1 |
| PAID → CANCELLED | Final state has zero PAID contribution |
| Business day changed on new revision | Old day group retracted in incremental state |
| `TreeMap` comparator omits tenant | Unintended collision caught |
| `valueMapper` returns null | Never use null to drop; reject/filter upfront |
| Merge function returns null | Never delete mappings accidentally |
| Merge function uses subtraction | Disqualified from deterministic parallel reduction |
| `(a,b)->b` on out-of-order source | Can pick stale record; caught by test |
| Reversed input order | Latest/group output still matches |
| `parallelStream()` | Identical latest/group output with valid merger |
| Duplicates across two partitions | Deduplicated by business identity before effects |
| Conflict on older revision alongside newer revision | **Still** caught when verifying each `RevisionKey` |
| Partial aggregate retry after timeout | Only one committed logical partial added |
| Source has pending/missing offsets | Not marked `FINAL` |
| Global count/sum right, group keys wrong | Per-group reconciliation catches mismatch |

### 15.2. Testing Algebraic Properties of Merges

For three valid values `a,b,c`, test across permutations and parenthesizations:

```java
// Conceptual example for a pure merger when all keys match.
Change left = newestRevision(newestRevision(a, b), c);
Change right = newestRevision(a, newestRevision(b, c));

if (!left.equals(right)) {
    throw new AssertionError("MERGE_NOT_ASSOCIATIVE");
}
```

However, **do not test only with three same-key entries while omitting per-revision conflict checks**. Max-revision can agree under both parenthesizations while still masking a conflict on an older revision. Include **explicit conflict-detection tests** like `checkExpectedFailures` in the Java demo.

For sum mergers, test large numbers, zeros, multiple contributors, and empty groups. With `double`, test within tolerance rather than exact equality; for exact VND money, prefer `BigDecimal` or integers with overflow guards.

### 15.3. Testing Reversed Sources and Parallel Execution

The test suite should compare:

```text
sequential(originalSource)
sequential(reversedSource)
parallel(originalSource)
partitionedAndMerged(originalSource)
```

Normalized, independent, revisioned records must yield the **same latest state** and **same group aggregates**. If an order-dependent "last wins" rule is intentional, it may deliberately break permutation invariance. **Verification criteria must match the contract**, rather than forcing commutativity onto every problem.

### 15.4. Math Checks Do Not Replace Source Verification

Suppose a `rev2` record is lost upstream; the valid set has only `rev1`. `toMap`, `parallelStream`, and full sorting over that incomplete set will all **PASS**, yet the business result is wrong. You need **source manifests/offset vectors**, state audits, and independent source recomputation to verify completeness. That is why the `DATA_PROCESSING` module clearly distinguishes **testing collector correctness** from **verifying end-to-end results**.

## 16. Common Pitfalls

| Pitfall | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using `toMap(key,value)` when valid revisions exist | Throws duplicate-key exception | Define merge and identity upfront |
| "Fixing" with `(a,b)->b` | Arrival order is not always business order | Select by revision/version |
| "Fixing" with `(a,b)->a` | Can retain stale copy, dropping corrections | Use explicit latest/first rule |
| Picking max amount as latest | Higher amount does not mean newer | Use revision as business order source |
| Treating equal amounts as duplicates | Distinct transactions can have same amount | Use business event/revision key |
| Treating `orderId` across tenants as one key | Merges unrelated orders | Composite `OrderKey` including tenant |
| Comparing revision without checking payload equality on ties | Hides same-version conflicts | Strict same-revision validation |
| Checking ties only on latest results | Older revision conflicts get dropped early | `toMap(RevisionKey)` before `toMap(OrderKey)` |
| Summing all change amounts | Double-counts revisions and duplicates | Resolve latest state/retractions before aggregating |
| Summing `Stats` of duplicate partial retries | Two attempts of same logical work added twice | Logical partial ID and commit status |
| Using `Map.size()` as source count | Map counts only distinct keys | Keep raw/accepted/duplicate/rejected counters |
| `TreeMap` comparator using `orderId` only | Same-ID tenants treated as duplicates | Full comparator consistent with `equals` |
| Using mutable objects as keys | Hash/equality changes after insert | Immutable record/canonical key |
| Allowing `valueMapper` to return null | NPE or unpredictable semantics | Validate/filter/route pending |
| Returning null from merge to "exclude" | `Map.merge` deletes mapping | Filter or record explicit decision |
| Mutating global counters inside merge | Parallel/retries miscount | Classify by `sourceRef` outside merge |
| Calling DB or sending emails in merge | Side effects lack exactly-once | Pure merge; transactional/idempotent sink |
| Picking `toConcurrentMap` assuming it fixes ordering | Concurrent does not ensure business order | Revisions, ownership, and explicit rules |
| Using `parallelStream` with non-associative collector | Result varies by combine tree | Verify associativity/commutativity |
| Summing `double` expecting exact equality | Floating-point rounding | `BigDecimal`/integer minor units |
| Assuming `toMap` returns ordered Map | `HashMap` does not guarantee encounter order | `TreeMap`/sorted output when required |
| Keeping all `RevisionKey`s forever | RAM grows with full history | State store, TTL, compaction, source replay |
| Blindly adding threads on sink 503 | Worsens retry storms/backpressure | Retry budget + durable backlog |
| Dropping parse errors without audit | Cannot reconcile against source | `REJECTED/QUARANTINE` with reason |
| Treating missing reference as permanently absent | Join data may arrive late | `PENDING`/reference snapshot policy |
| Merging partials before all partitions finish | Output may be incomplete | Source coverage + publication gate |
| Publishing map with unresolved conflicts | Business state is ambiguous | Block or mark `PRELIMINARY` per contract |

## 17. Practice Exercises

**Exercise 1 — Default failure.** Given `List.of(("A",10),("A",20))` and `Collectors.toMap(key,value)` with no merger, what will Java do? Why is this behavior useful in configuration tables forbidding duplicate keys?

**Exercise 2 — Two meanings of same key.** Three transactions with distinct IDs on the same day/tenant have amounts 100, 200, and 300. When building `Map<GroupKey,Stats>`, should you keep the newest or sum all three? What are the right count and sum?

**Exercise 3 — Latest revision.** `T1/O1` has `rev1=100`, `rev2=150`, and duplicate `rev2=150`. Is `toMap(OrderKey,Change,(a,b)->b)` correct if `rev1` is delivered after `rev2`? Write a better merge rule.

**Exercise 4 — Conflict.** Two changes `T1/O1/rev2` have amounts 150 and 999. Why is `Math.max(amount)` invalid? What error or policy handling should apply?

**Exercise 5 — Masked conflict.** An order has `rev1/100`, `rev1/999`, and `rev2/150`. Explain why running only `toMap(OrderKey, maxRevision)` can fail to detect the `rev1` conflict. How does the two-stage `toMap` design work?

**Exercise 6 — Composite key.** `T1/O1` and `T2/O1` share the same `orderId`. What happens if `Change::orderId` is the key? Why is `record OrderKey(String tenantId,String orderId)` better?

**Exercise 7 — Associativity.** Compute `(10-3)-2` and `10-(3-2)`. Why should `(a,b)->a-b` not be used in a parallel collector expected to yield identical results under different combine orders?

**Exercise 8 — Idempotence.** Given a single 100 VND payment delivered twice, what does `BigDecimal::add` produce without deduplication? For latest revision state, should choosing between equal entries change state?

**Exercise 9 — Metrics.** Across the lesson's 20 deliveries, determine counts for valid, rejected, duplicate revision deliveries, distinct `RevisionKey`, distinct `OrderKey`, latest PAID, latest CANCELLED, and total PAID revenue.

**Exercise 10 — Comparing two groups.** Why does `T1/O1/rev1 PAID 100` on day 28 not contribute to final snapshot revenue even though it is valid? Which revision replaced it and which group receives the contribution?

**Exercise 11 — CANCELLED.** `T1/O2` has `rev1=PAID 200`, `rev2=CANCELLED 200`. How does summing every PAID delivery go wrong? How do full rebuild and incremental retraction differ?

**Exercise 12 — TreeMap.** Why can a comparator using only `orderId` lose data when two tenants share an `orderId`? Write a comparator comparing `tenantId` then `orderId`.

**Exercise 13 — Nulls.** A `valueMapper` returns null due to a missing customer reference. Why should the record be held in `PENDING` instead of returning null inside `toMap`? What does `Map.merge` mean if a merger returns null?

**Exercise 14 — Legitimate duplicates by GroupKey.** Six latest PAID orders fall into four groups. What happens for group `T1/day29` (three orders) if `toMap(GroupKey, Stats)` lacks a merger? Write the correct merger.

**Exercise 15 — Reverse and parallel.** Why does the demo compare maps under reversed input order and parallel execution? In what scenario could results legitimately differ if a contract intentionally picks first encounter?

**Exercise 16 — Streaming correction.** `T1/O1` has `rev1 PAID 100` on day 28 and `rev2 PAID 150` on day 29. List the count/sum deltas for both groups; why is simply adding `+150` wrong?

**Exercise 17 — Windows.** How many 10-minute sliding windows with a 5-minute slide contain event `10:07`? Why is `sum(window.count)` not necessarily equal to the count of unique logical events?

**Exercise 18 — Distributed.** Worker A retains only local latest `rev2` for `O1`, worker B holds `rev1/999`, while A had earlier seen `rev1/100`. What happens if the coordinator merges only local latest values? How does reducing by `RevisionKey` help?

**Exercise 19 — Partial retry.** `p0` emits partial `(count=2,sum=150)`, `p1` emits `(count=3,sum=275)`, and then `p1` retries the same partial. What are the true count/sum, and what wrong totals result if both attempts are merged?

**Exercise 20 — Memory.** With 1,000,000 `RevisionKey`s, 100,000 `OrderKey`s, and 5,000 `GroupKey`s, how many logical entries do the two stage maps and aggregate map hold when populated? Why is this not the actual heap size in bytes?

**Exercise 21 — Backpressure.** Source emits 12,000 records/s, sink completes 8,000 records/s. Roughly how large does the backlog grow after 60 seconds? Does `toConcurrentMap` resolve the sink bottleneck?

**Exercise 22 — Testing.** List at least five automated tests needed to verify `toMap` never drops events or picks wrong revisions under duplicates, conflicts, out-of-order arrivals, and replay.

**Exercise 23 — Publication.** Why does `GOLDEN_RECONCILIATION=PASS` in the finite-List demo not prove a streaming job has completed on a broker? What metadata and publication conditions are required?

**Exercise 24 — Comparing collectors.** When all versions must be retained for audit, is `toMap` picking max revision sufficient? What collector/state should be used, and what memory risk arises on an unending stream?

### 17.1. Self-Check Answers

1. `IllegalStateException`; this catches uniqueness violations instead of silently picking one value.
2. `Stats(count=3,sum=600)`: these are multiple valid contributions for the same `GroupKey`, requiring `Stats::plus`.
3. Can fail when `rev1` arrives late; compare revisions, and on ties verify canonical payload equality.
4. Differing amounts on the same revision indicate a conflict; stop/quarantine/investigate or request a new revision per contract.
5. Max `rev2` can eliminate both `rev1` records before direct comparison; collect/check `RevisionKey` first, then select max per `OrderKey`.
6. Wrongly merges two tenants; use an immutable composite key with proper equality/hashing.
7. Results **5** and **9**; subtraction is non-associative.
8. Summing yields **200** (double counting); latest state must be idempotent for canonical duplicates.
9. **18 valid, 2 rejected, 2 duplicate revisions, 16 distinct revisions, 9 orders, 6 latest PAID, 3 latest CANCELLED, total 1,245 VND.**
10. `Rev2 PAID 150` on day 29 superseded `rev1 PAID 100` on day 28; the final snapshot contributes only to day 29.
11. Full rebuild selects `CANCELLED` then filters `PAID`; incremental must retract `(count=1,sum=200)` from `rev1`'s group.
12. Comparator compares `tenantId` then `orderId`, consistent with `OrderKey.equals`.
13. `PENDING` preserves lineage/retryability; `Map.merge` deletes the mapping if the merger returns null.
14. Duplicate `GroupKey` makes the two-arg collector throw; use `Stats::plus` for independent latest PAID orders.
15. Order-independence checks apply to max revision/sum; contracts requiring first-encounter order are not permutation-invariant.
16. Retract `(-1,-100)` from day 28/T1, add `(+1,+150)` to day 29/T1.
17. **Two** windows: `[10:00,10:10)` and `[10:05,10:15)`; one event has two memberships.
18. Can hide `rev1` conflict; verify all same-`RevisionKey` entries before picking/merging local latest.
19. Correct `count=5,sum=425`; wrong `count=8,sum=700` if `p1` is summed twice.
20. **1,105,000 logical entries**, excluding object/map nodes, `List`, `String`, `BigDecimal`, and GC overhead.
21. About **240,000 records** of backlog; a concurrent map neither increases sink throughput nor adds durability.
22. Tests: default throws on duplicate, equal same-rev succeeds, same-rev conflict fails, late older rev ignored, reversed+parallel match, cross-tenant isolated, null/invalid handled, snapshot counts verified.
23. Needs source snapshot/partition offset vector, source coverage, pending/quarantine/conflict status, state/sink checkpoints, and output version.
24. Needs `groupingBy(OrderKey)` for history or an appropriate audit/state store; retaining unbounded versions grows RAM/disk without limit.

## 18. Pre-Use Checklist for `Collectors.toMap` in Pipelines

| Question | What to Confirm |
| --- | --- |
| **Key unit** | Tenant/order, revision, group, or event ID? |
| **What is a duplicate key?** | Duplicate delivery, new revision, conflict, or multiple contributions? |
| **Equality** | Do `equals/hashCode`/comparator match business identity? |
| **Normalization** | Trim/case/timezone/amount/rounding applied before collect? |
| **Null/invalid** | No arbitrary null returns; explicit audit/quarantine/pending? |
| **Merge contract** | Keep first/last, max revision, sum, max score, or throw? |
| **Version tie** | Are differing payloads on the same revision detected? |
| **Historical conflicts** | Must all `RevisionKey`s be verified before picking latest? |
| **Algebra** | Do associativity, commutativity, idempotence fit execution mode? |
| **Parallelism** | No side effects/shared mutable state inside merge? |
| **Map supplier** | Need `HashMap`/`TreeMap`/`LinkedHashMap` and what order? |
| **Group aggregate** | Summing latest eligible contributions rather than revisions? |
| **Streaming** | Old-state retraction, checkpoint, TTL, late policy defined? |
| **Distributed** | Key ownership, global conflict/dedup, winning partial attempts? |
| **Memory** | `RevisionKey`/`OrderKey`/`GroupKey` cardinalities, bytes, retention? |
| **Backpressure** | Bounded queues, retry budget, durable source/pending? |
| **Reconciliation** | Raw→valid→revision→latest→group counters and per-group sums? |
| **Publication** | Emit `FINAL` only when source coverage/validation/pending pass? |
| **Testing** | Golden data, reverse, parallel, same-rev conflict, crash/replay? |

### Key Takeaways

- **`Collectors.toMap(keyMapper,valueMapper)` throws `IllegalStateException` on duplicate keys.** This is helpful when keys must be unique. When duplicates are valid, use an overload with a `mergeFunction` matching the data's semantics.
- **No single "keep last" merger fits all pipelines.** Latest entity state must compare revision/version; independent contributions to a `GroupKey` must sum `count/sum`; differing payloads on the same revision must raise **CONFLICT**.
- **To detect conflicts even on older revisions**, validate `toMap(RevisionKey, Change, strictSameRevision)` **before** `toMap(OrderKey, Change, newestRevision)`. Selecting max revision too early can mask historical conflicts.
- **Parallel/distributed merges require suitable algebraic properties**: associativity, and commutativity when ordering is not guaranteed; idempotence helps with duplicates. Never cause side effects in merge functions or substitute arrival order for business version.
- **`toMap` only solves key-value collection over a given input set.** Batch, streaming, and distributed systems still require normalization, deduplication, source-coverage verification, state/retractions, checkpoints/idempotency, backpressure, and publication gates. A map that is right on seen data **does not prove the source is complete**.

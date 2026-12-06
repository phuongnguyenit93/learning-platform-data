# Using Map to Group, Count, and Look Up Reference Data

> **Chapter:** Collections in Java  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

Suppose a sales system receives millions of transaction rows. Each row has `orderId`, `customerId`, region, currency, amount, and status. An analytical requirement must answer three questions:

1. How many paid orders exist per customer or customer segment?
2. What are total revenue and transaction counts by `(region, currency, customerSegment)`?
3. When an order carries only `customerId`, how do we quickly look up customer details in another reference table without scanning the entire table every time?

All three questions revolve around **keys**. In Java, `Map<K,V>` is a fundamental tool for turning an “iterate every pair of records” problem into “build a key index, then look up or update.” When you choose the right key, value, data scope, and duplicate policy, `Map` forms the backbone of **grouping**, **counting**, **aggregation**, **deduplication**, and **join/enrichment**.

However, `Map` does not guarantee business correctness by itself. If two sources record region codes under different conventions, keys split apart. If `customerId` is not unique, a single-valued `Map` can conceal duplicate records. Using bare `put` can overwrite newer revisions or accidentally mutate reference data. Sharing a mutable `HashMap` across threads causes corrupted results or races. If the source replays a transaction, `merge` on revenue can double-count money without throwing any exception.

**Core principle:** `Map` organizes data around a **key-identification function** and a **value contract**. To use it properly in DATA_PROCESSING, you must specify: *what each key represents, how many records may share a key, whether values store raw records or aggregated state, how missing lookups are handled, and how retries/corrections are reflected*.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain `Map<K,V>`, key uniqueness, `equals`/`hashCode`, key immutability, and the relationship between `Map` and grouping/joining.
2. Choose `HashMap`, `LinkedHashMap`, `TreeMap`, `ConcurrentHashMap`, or immutable maps based on ordering, performance, concurrency, and ownership requirements.
3. Use `get`, `getOrDefault`, `containsKey`, `putIfAbsent`, `merge`, `computeIfAbsent`, and `compute` with exact semantics, avoiding conflating “absent” with “null value.”
4. Count records by key via loop-based `Map.merge` or `Collectors.groupingBy(..., counting())` without retaining all records.
5. Build accumulators for count, sum, min/max, and average; recognize when default `groupingBy` retaining `List`s consumes excessive memory.
6. Build a `Map<Id, Reference>` index for one-to-one/many-to-one lookups, detect duplicates/conflicts, and distinguish `NOT_FOUND` from infrastructure failures.
7. Implement a standalone Java 17 example: customer indexing, order deduplication, joining, three-dimensional grouping, counting, and summing with `BigDecimal`, cross-checked with the Stream API.
8. Analyze complexity in terms of input rows `N`, reference rows `M`, distinct keys `K`, and joined rows `E`, avoiding unwarranted Big-O assumptions.
9. Apply maps to batch, streaming, keyed/window state, and distributed execution without losing data on retry or corrupting checkpoints.
10. Write tests for duplicate keys, nulls, missing references, cardinality, currencies, ordering, concurrency, and replays.

## 2. What Does `Map<K,V>` Store and What Does It Not Store?

In Java, a `Map<K,V>` maps **each key K** to at most **one value V** at a time. That is a property of the data structure, **not** an assertion that each key appears only once in the source data.

Example:

```java
Map<String, Long> counts = new HashMap<>();
counts.put("HCM", 3L);
counts.put("HN", 2L);
```

The map itself stores only two entries:

```text
"HCM" → 3
"HN"  → 2
```

Yet each entry can summarize many events. If you must retain the history of every HCM event, the value must be another structure such as `List<Event>`. If you need only counts, `Long` suffices; if you need revenue and counts, use a `Summary` holding `count` and `sum`.

### Three Common Value Shapes

| Problem | Key | Value | Meaning |
| --- | --- | --- | --- |
| Counting | `region` | `Long` | Number of contributions per region |
| Aggregation | `(region,currency,window)` | `Summary(count,sum,min,max)` | State sufficient to build reports |
| Reference lookup | `customerId` | `Customer` | One canonical reference record per ID |
| Multi-value index | `customerId` | `List<Order>` | Multiple records belonging to the same ID |
| Dedup | `(tenantId,eventId,revision)` | `Fingerprint/Decision` | Detects replays and conflicts |
| Versioned | `customerId` | `NavigableMap<effectiveTime,CustomerVersion>` | Point-in-time reference lookup |
| Latest-state | `deviceId` | `Snapshot(revision,value)` | Latest version per contract |

**A key present in the map** proves only that an entry exists within that map's scope. It does not prove that all source data was processed, committed to the sink, or deduplicated across all workers.

## 3. Choosing a Map Type by Contract, Not Habit

| Map Type | Order | Typical Update/Lookup | When Appropriate | Notes |
| --- | --- | --- | --- | --- |
| `HashMap` | No guaranteed iteration order | Expected average near `O(1)` with good hashes | Indexes, counts, sequential accumulators | Not thread-safe; collisions/rehashing/GC affect cost |
| `LinkedHashMap` | Insertion order by default; configurable access-order | Expected average near `O(1)` | Need iteration in key insertion order | Linked-entry overhead; does not replace input ordering protocols |
| `TreeMap` | Sorted by natural order/comparator | `O(log K)` | Range queries, `floorEntry`, as-of lookup | Comparator must be consistent with key/equals semantics |
| `ConcurrentHashMap` | No overall order guarantee | Concurrency-friendly; depends on contention | Multi-threaded updates/lookups | Disallows null keys/values; aggregate snapshots not atomic |
| `Map.of(...)` | No order commitment | Structurally immutable, small size | Fixed config or lookup tables | Disallows nulls; duplicate keys throw |
| `Map.copyOf(map)` | No order commitment | Unmodifiable view detached from mutable source | Returning stable key/value snapshots | **Shallow** immutability if values are mutable objects |
| `Collections.unmodifiableMap(map)` | Follows wrapped map | Blocks writes via wrapper | Exposing read-only API | **Not** a snapshot: mutations to backing map show through |

### Do We Need to Preserve Order When Grouping?

For counting by region, usually only the `key → count` mapping matters, not iteration order. When exporting CSV/test reports, however, you need **reproducible order**; you can:

- Use `TreeMap` with a deterministic comparator.
- Or accumulate quickly in `HashMap`, then sort entries **at output time**.
- Use `LinkedHashMap` when you intentionally want **key insertion order** during sequential processing.

Never treat iteration order of `HashMap` or `Map.copyOf` as source arrival order. In parallel/distributed processing, “first-inserted key” order can also shift when merging partials.

### Can One Map Have Duplicate Values?

Yes. Multiple keys can point to equal values. What is **impossible** in a single-valued `Map` is having **two independent entries with equal keys per `equals`**. When the source contains multiple rows sharing a key, you must decide whether to *merge*, *replace*, *collect into a list*, *resolve versions*, or *raise a conflict*.

## 4. Keys of a Map: `equals`, `hashCode`, and Immutability

Two keys are treated as the same key in `HashMap` when their `equals` method returns true (organized for search via a compatible `hashCode`).

Core contract:

\[
a.equals(b) \Rightarrow a.hashCode() = b.hashCode().
\]

The converse is **false**: two distinct keys can share a hash. Therefore never use `hashCode()` alone as a business identifier, and never treat a hash collision as evidence that two events are identical.

### Using `record` for Multi-Dimensional Keys

```java
record SalesKey(
    String tenantId,
    String region,
    String currency,
    java.time.Instant windowStart
) {}
```

Java automatically generates `equals`/`hashCode`/`toString` from the record components. However, **records are only shallowly immutable**: if a component references a mutable `List` or array, the key can still mutate logically. Use immutable components like `String`, `Instant`, `UUID`, and enums, or protect with defensive copies.

In a multi-tenant system where `customerId="c1"` is unique only **within a tenant**, use `(tenantId,customerId)`. When grouping revenue by currency, never omit currency from the key and sum USD with VND.

### Mutable Keys Can Make Data Unreachable

```java
// COUNTEREXAMPLE: a mutable List is an unsafe key.
List<String> key = new ArrayList<>(List.of("HCM", "VND"));
Map<List<String>, Integer> map = new HashMap<>();
map.put(key, 3);

key.set(0, "HN");           // Alters equals/hashCode!
Integer count = map.get(key); // May fail to find the entry.
```

You cannot fix this by “calling `rehash` manually”—`HashMap` exposes no such operation. Replace it with an immutable `record SalesKey(String region,String currency)` or defensive-copy before inserting into the map.

### Normalize Before Building Keys

`"hcm"`, `" HCM "`, and `"HCM"` may need to map to the same key per policy:

```java
String regionKey = rawRegion.strip()
    .toUpperCase(Locale.ROOT);
```

This snippet requires `rawRegion` and `java.util.Locale` in scope. Do not normalize on only one worker; **every partition and every replay** must apply the exact same rule version. Never depend on the machine's default locale when casing forms part of a reproducible key.

For Unicode/natural-language keys, `trim/strip/toUpperCase` alone may be insufficient or may erase valid distinctions. Lock down Unicode normalization, locale, case-folding, and comparison contracts explicitly.

## 5. Map Operations You Must Distinguish

```java
Map<String, Long> counts = new HashMap<>();

counts.put("HCM", 1L);       // Inserts/replaces value, returns previous.
Long raw = counts.get("HN"); // null if absent or mapped-to-null.
boolean exists = counts.containsKey("HCM"); // true.

long current = counts.getOrDefault("HN", 0L);
counts.put("HN", current + 1L);
counts.merge("HCM", 1L, (a, b) -> Math.addExact(a, b));
```

Read the semantics carefully:

- `put(k,v)` **replaces** any existing value if the key exists; it never sums or appends automatically.
- `putIfAbsent(k,v)` writes if no valid mapping exists, though in some implementations an existing `null` mapping is also treated as absent.
- `get(k)` returns `null` if the key is absent **or** mapped to `null` in a null-permitting map.
- `containsKey(k)` distinguishes **entry present** from **entry absent**, without validating the value.
- `getOrDefault(k,default)` returns default **only when absent**; if the key exists with a `null` value, it may return `null`.
- `merge(k,v,remappingFunction)` combines the new value with the old one; in some null-mapping cases it behaves like setting the new value; if the function returns `null`, the entry is removed.
- `computeIfAbsent(k,f)` initializes accumulators/multi-value lists when missing, though should not be abused for slow I/O or side effects.
- `compute(k,f)` updates or deletes the mapping if the remapping function returns `null`; understand this before using.
- `replace` never creates an entry when absent, useful when updates are allowed only on existing keys.

### Do Not Use `getOrDefault` to Disambiguate Nulls

```java
Map<String, String> ref = new HashMap<>();
ref.put("c1", null);

System.out.println(ref.containsKey("c1"));      // true
System.out.println(ref.get("c1"));              // null
System.out.println(ref.getOrDefault("c1", "?")); // null
System.out.println(ref.getOrDefault("c2", "?")); // "?"
```

In a pipeline **reference index**, it is simpler to **forbid null values** and model missing keys explicitly as unmatched. When representing “looked up but not found,” use a dedicated result type carrying provenance/version instead of letting an ambiguous `null` propagate across stages.

### `computeIfAbsent` for List-Valued Groups

```java
Map<String, List<String>> ordersByCustomer = new HashMap<>();

ordersByCustomer
    .computeIfAbsent("c1", ignored -> new ArrayList<>())
    .add("order-001");

ordersByCustomer
    .computeIfAbsent("c1", ignored -> new ArrayList<>())
    .add("order-002");
```

The result has one key `"c1"` with two orders. **This is a 1→n index**, not a unique 1→1 index. It retains raw/order ID lists, so memory grows with element count `N`. With concurrent maps, an `ArrayList` created by `computeIfAbsent` is still not thread-safe; proper structure/ownership is required.

## 6. Counting by Key with `Map.merge`

A common task is counting events by region after filtering:

```java
Map<String, Long> byRegion = new HashMap<>();

for (Order order : orders) {
    if (!order.status().equals("PAID")) {
        continue;
    }

    byRegion.merge(
        order.region(),
        1L,
        (oldValue, increment) ->
            Math.addExact(oldValue, increment)
    );
}
```

This is a **contextual snippet**; `Order` and `orders` are defined in the application. `Math.addExact` surfaces `long` overflow instead of wrapping silently. Even if counts rarely approach `Long.MAX_VALUE`, financial/audit data still needs an explicit overflow policy.

### Two Expressions with Equivalent Intent

```java
// Way 1: read default then update.
long old = byRegion.getOrDefault("HCM", 0L);
byRegion.put("HCM", Math.addExact(old, 1L));

// Way 2: merge directly.
byRegion.merge("HCM", 1L, Math::addExact);
```

When multiple threads update the same `HashMap`, **neither approach is safe** without synchronization/ownership. `merge` on `HashMap` does not turn it into a concurrent data structure.

### With the Stream API

```java
Map<String, Long> countByRegion = orders.stream()
    .filter(order -> order.status().equals("PAID"))
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

When only counts are needed, `Collectors.counting()` is the right downstream collector, avoiding retaining every `Order` inside a `List`.

### Pitfall: Default `groupingBy` Retains Lists

```java
Map<String, List<Order>> fullGroups = orders.stream()
    .collect(Collectors.groupingBy(Order::region));
```

This call **retains references to every Order** inside lists. When N is large, auxiliary memory overhead is roughly `O(N+K)` (excluding the input objects themselves). If you need only count/sum, use a downstream collector or direct accumulator to keep roughly `O(K)` state, assuming each accumulator has bounded size.

## 7. Combining Count and Sum in One Map

When both count and total amount are needed, define an immutable summary record:

```java
record Summary(long count, BigDecimal amountTotal) {
    static Summary one(BigDecimal amount) {
        return new Summary(1L, amount);
    }

    Summary merge(Summary other) {
        return new Summary(
            Math.addExact(count, other.count),
            amountTotal.add(other.amountTotal)
        );
    }
}
```

This snippet needs `import java.math.BigDecimal` and placement in a suitable class/compilation unit.

With a multi-dimensional key:

```java
record GroupKey(String region, String currency, String segment) {}

Map<GroupKey, Summary> summaries = new HashMap<>();

GroupKey key = new GroupKey("HCM", "VND", "VIP");
summaries.merge(
    key,
    Summary.one(new BigDecimal("100.00")),
    Summary::merge
);
```

**Values do not have to be single integers.** They can be `(count,sum,min,max)` summaries or richer state, provided `merge` is clearly defined and duplicates/corrections are resolved before adding.

### Computing Averages Correctly

If worker A has 100 records averaging 10 and worker B has one record averaging 100, averaging the two averages `(10+100)/2=55` is wrong. The right formula is:

\[
\operatorname{avg}
=\frac{\sum_i\operatorname{sum}_i}{\sum_i\operatorname{count}_i}
=\frac{1000+100}{100+1}
\approx 10.89.
\]

Therefore the accumulator must retain `(sum,count)` and divide only when finalizing. For `BigDecimal.divide`, select `scale` and `RoundingMode` per policy.

### Min/Max and Top-K Differ from Addition

Partial `min`/`max` can merge under a consistent comparator. However, taking top-1 on each worker and picking the global top-1 **is unsafe** if a key receives contributions across multiple workers. A key ranking second on each worker can rank first once summed globally.

Thus `Map.merge` is merely an API applying a function; **correctness depends on the merge law's semantics and the set of contributions**.

## 8. Reference Data Lookup with Map: Index First, Join Later

Suppose the data contains:

```text
Orders:
o01, customerId=c1, amount=100
o02, customerId=c2, amount=200
o03, customerId=c1, amount=50

Customers:
c1, segment=RETAIL
c2, segment=VIP
```

The naive expensive approach scans **all Customers for each Order**:

```java
// COUNTEREXAMPLE: N orders × M customers
for (Order order : orders) {
    for (Customer customer : customers) {
        if (order.customerId().equals(customer.customerId())) {
            // enrichment...
        }
    }
}
```

With N orders and M customers, comparisons can reach `O(NM)`.

Instead:

```java
Map<String, Customer> customersById = new HashMap<>();
for (Customer customer : customers) {
    Customer previous = customersById.putIfAbsent(
        customer.customerId(), customer
    );
    if (previous != null && !previous.equals(customer)) {
        throw new IllegalStateException(
            "Conflicting reference for " + customer.customerId()
        );
    }
}

for (Order order : orders) {
    Customer customer = customersById.get(order.customerId());

    if (customer == null) {
        // No matching record in the selected snapshot.
        // Quarantine / unmatched / left join policy.
        continue;
    }

    // Build enriched record or update aggregate.
}
```

With good hashes and a fully loaded reference, building the index takes roughly `O(M)` and scanning/looking up N orders takes roughly `O(N)` **expected**, compared to `O(NM)` for nested loops. Index memory is roughly `O(K_ref)`, where `K_ref` is the number of unique reference keys.

### Missing Lookup Differs from Lookup Error

- `Map.get(id)==null` on a **successfully loaded index snapshot** with non-null values represents a valid `NOT_FOUND`.
- A DB/reference service timeout **does not mean** the key does not exist.
- A failed or partition-incomplete reference snapshot must never be treated as a complete index.
- References whose versions change mid-join require explicit snapshot/as-of/event-time rules.

**Only use a missing lookup to drop/quarantine records when you know the index was fully built from a correctly versioned and complete reference source per contract.**

### Why Not Call `put` Blindly?

```java
customersById.put("c1", new Customer("c1", "RETAIL"));
customersById.put("c1", new Customer("c1", "VIP"));
```

The second call overwrites the first without raising an error. If the source guarantees unique `customerId`, blind overwriting destroys evidence of bad data. If the source permits versions/corrections, you need an authoritative winner selection by revision/effective time, not arbitrary file read order.

## 9. Complete Java 17 Example: Indexing, Dedup, Joining, Grouping, and Reconciliation

This example runs standalone on **Java 17**, requiring no Spring, database, or external libraries. It includes:

- **5 customer reference rows**, where c1 appears twice **with identical content**; builds an index of **4 unique customers** and records 1 equivalent duplicate.
- **11 source order rows**, consisting of 10 unique order IDs plus an exact replay of o02.
- **One `CANCELLED` order** handled under `REJECTED` policy, contributing no revenue.
- **One `PAID` order referencing c9 absent from the customer snapshot**, flagged `MISSING_REFERENCE` instead of guessing a segment.
- **8 successfully enriched PAID orders**, aggregated into **4 groups** by `(region,currency,segment)`.
- Cross-checking `Map.merge` count/sum against `Collectors.groupingBy(..., counting())`.
- Detecting a reference conflict when c1 appears with two different segments.
- Never relying on `HashMap` iteration order: sorting entries before printing.

Save as `MapGroupingCountingLookupDemo.java`, compile and run with Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class MapGroupingCountingLookupDemo {
    record Customer(String customerId, String segment) {
        Customer {
            customerId = Objects.requireNonNull(
                customerId, "customerId").strip();
            segment = Objects.requireNonNull(
                segment, "segment").strip()
                    .toUpperCase(Locale.ROOT);

            if (!customerId.matches("[a-z0-9-]{1,32}")
                    || !Set.of("RETAIL", "VIP")
                        .contains(segment)) {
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
                    || !region.matches("[A-Z]{2,10}")
                    || !currency.matches("[A-Z]{3}")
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

    record Summary(long count, BigDecimal total) {
        Summary {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "Summary must be nonempty");
            }
            Objects.requireNonNull(total, "total");
        }

        static Summary one(BigDecimal amount) {
            return new Summary(1L, amount);
        }

        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count),
                total.add(other.total)
            );
        }
    }

    record IndexBuild(
        Map<String, Customer> byId,
        int identicalDuplicates
    ) {}

    record Enriched(
        Order order, Customer customer, GroupKey key
    ) {}

    record Result(
        Map<GroupKey, Summary> groups,
        Map<String, Long> countByCustomer,
        List<Enriched> accepted,
        int inputRows,
        int uniqueOrders,
        int duplicates,
        int rejected,
        int missingReference
    ) {}

    static IndexBuild indexCustomers(
        List<Customer> references
    ) {
        Map<String, Customer> index = new HashMap<>();
        int identicalDuplicates = 0;

        for (Customer customer : references) {
            Customer existing = index.putIfAbsent(
                customer.customerId(), customer
            );

            if (existing != null) {
                if (!existing.equals(customer)) {
                    throw new IllegalStateException(
                        "Conflicting customer ID: "
                        + customer.customerId()
                    );
                }
                identicalDuplicates++;
            }
        }

        return new IndexBuild(
            Map.copyOf(index), identicalDuplicates
        );
    }

    static Result process(
        List<Order> orders, Map<String, Customer> index
    ) {
        Map<String, Order> seenByOrderId = new HashMap<>();
        Map<GroupKey, Summary> groups = new HashMap<>();
        Map<String, Long> countByCustomer = new HashMap<>();
        List<Enriched> accepted = new ArrayList<>();

        int duplicates = 0;
        int rejected = 0;
        int missingReference = 0;

        for (Order order : orders) {
            Order previous = seenByOrderId.putIfAbsent(
                order.orderId(), order
            );

            if (previous != null) {
                if (!previous.equals(order)) {
                    throw new IllegalStateException(
                        "Conflicting order ID: "
                        + order.orderId()
                    );
                }
                duplicates++;
                continue;
            }

            if (!order.status().equals("PAID")) {
                rejected++;
                continue;
            }

            Customer customer = index.get(order.customerId());
            if (customer == null) {
                missingReference++;
                continue;
            }

            GroupKey key = new GroupKey(
                order.region(),
                order.currency(),
                customer.segment()
            );

            groups.merge(
                key,
                Summary.one(order.amount()),
                Summary::merge
            );

            countByCustomer.merge(
                order.customerId(),
                1L,
                (left, right) -> Math.addExact(left, right)
            );

            // Kept only for the Stream test oracle below.
            // Production can omit List<Enriched>
            // if only aggregated state is needed.
            accepted.add(new Enriched(order, customer, key));
        }

        return new Result(
            Map.copyOf(groups),
            Map.copyOf(countByCustomer),
            List.copyOf(accepted),
            orders.size(),
            seenByOrderId.size(),
            duplicates,
            rejected,
            missingReference
        );
    }

    static BigDecimal groupTotal(
        Map<GroupKey, Summary> groups,
        String region, String currency, String segment
    ) {
        Summary summary = groups.get(
            new GroupKey(region, currency, segment)
        );
        if (summary == null) {
            throw new IllegalStateException(
                "Expected group is missing");
        }
        return summary.total();
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Order order(
        String id, String customer, String region,
        String currency, String amount, String status
    ) {
        return new Order(
            id, customer, region, currency,
            new BigDecimal(amount), status
        );
    }

    public static void main(String[] args) {
        List<Customer> references = List.of(
            new Customer("c1", "RETAIL"),
            new Customer("c2", "VIP"),
            new Customer("c3", "RETAIL"),
            new Customer("c4", "VIP"),
            new Customer("c1", "RETAIL")  // Exact duplicate.
        );

        IndexBuild built = indexCustomers(references);
        check(references.size() == 5
                && built.byId().size() == 4
                && built.identicalDuplicates() == 1,
            "Reference index accounting failed");

        List<Order> orders = List.of(
            order("o01", "c1", "hcm", "VND",
                "100.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID"),
            order("o03", "c1", " HCM ", "VND",
                "50.00", "PAID"),
            order("o04", "c3", "HN", "VND",
                "70.00", "PAID"),
            order("o05", "c4", "HCM", "USD",
                "10.00", "PAID"),
            order("o06", "c2", "HCM", "VND",
                "20.00", "CANCELLED"),
            order("o07", "c9", "HCM", "VND",
                "30.00", "PAID"), // Missing customer c9.
            order("o08", "c2", "HCM", "VND",
                "80.00", "PAID"),
            order("o09", "c3", "HN", "VND",
                "20.00", "PAID"),
            order("o10", "c4", "HCM", "USD",
                "5.00", "PAID"),
            order("o02", "c2", "HCM", "VND",
                "200.00", "PAID") // Exact replay of o02.
        );

        Result result = process(orders, built.byId());

        check(result.inputRows() == 11
                && result.uniqueOrders() == 10
                && result.duplicates() == 1
                && result.rejected() == 1
                && result.missingReference() == 1
                && result.accepted().size() == 8,
            "Input decision accounting failed");

        check(result.groups().size() == 4,
            "Wrong number of aggregate groups");

        check(groupTotal(result.groups(),
                "HCM", "VND", "RETAIL").compareTo(
                    new BigDecimal("150.00")) == 0,
            "Wrong HCM/VND/RETAIL sum");

        check(groupTotal(result.groups(),
                "HCM", "VND", "VIP").compareTo(
                    new BigDecimal("280.00")) == 0,
            "Wrong HCM/VND/VIP sum");

        check(groupTotal(result.groups(),
                "HN", "VND", "RETAIL").compareTo(
                    new BigDecimal("90.00")) == 0,
            "Wrong HN/VND/RETAIL sum");

        check(groupTotal(result.groups(),
                "HCM", "USD", "VIP").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Wrong HCM/USD/VIP sum");

        // Second oracle: Stream counting() over accepted
        // enriched records in the demo.
        Map<GroupKey, Long> countsFromStream =
            result.accepted().stream()
                .collect(Collectors.groupingBy(
                    Enriched::key,
                    Collectors.counting()
                ));

        check(countsFromStream.size()
                == result.groups().size(),
            "Stream/group counts have different keys");

        for (var entry : result.groups().entrySet()) {
            check(Objects.equals(
                    countsFromStream.get(entry.getKey()),
                    entry.getValue().count()),
                "Map.merge and Stream counting disagree");
        }

        long sumGroupCounts = result.groups().values().stream()
            .mapToLong(Summary::count)
            .sum();
        check(sumGroupCounts == result.accepted().size(),
            "Group cardinality is not conserved");

        Map<String, BigDecimal> totalByCurrency =
            new HashMap<>();
        result.groups().forEach((key, value) ->
            totalByCurrency.merge(
                key.currency(), value.total(),
                BigDecimal::add
            )
        );

        check(totalByCurrency.get("VND").compareTo(
                new BigDecimal("520.00")) == 0
                && totalByCurrency.get("USD").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Wrong currency totals");

        // If the same customer ID has two different segments,
        // do not silently overwrite.
        boolean referenceConflictDetected = false;
        try {
            indexCustomers(List.of(
                new Customer("c1", "RETAIL"),
                new Customer("c1", "VIP")
            ));
        } catch (IllegalStateException expected) {
            referenceConflictDetected = true;
        }
        check(referenceConflictDetected,
            "Reference conflict not detected");

        System.out.println(
            "Reference rows=5, unique=4, equivalentDuplicates=1");
        System.out.println(
            "Input rows=11, unique orders=10, duplicates=1");
        System.out.println(
            "Accepted=8, rejected=1, missingReference=1");
        System.out.println("Groups=4");

        List<Map.Entry<GroupKey, Summary>> sorted =
            new ArrayList<>(result.groups().entrySet());

        sorted.sort(
            Comparator
                .comparing(
                    (Map.Entry<GroupKey, Summary> e) ->
                        e.getKey().region())
                .thenComparing(e -> e.getKey().currency())
                .thenComparing(e -> e.getKey().segment())
        );

        for (var entry : sorted) {
            GroupKey key = entry.getKey();
            Summary summary = entry.getValue();
            System.out.println(
                key.region() + "/" + key.currency() + "/"
                + key.segment()
                + ": count=" + summary.count()
                + " total=" + summary.total()
            );
        }

        System.out.println(
            "Currency VND=520.00 USD=15.00");
        System.out.println(
            "Reference conflict detected: PASS");
        System.out.println(
            "Map vs Stream counting: PASS");
        System.out.println(
            "Reconciliation: PASS");
    }
}
```

Expected output:

```text
Reference rows=5, unique=4, equivalentDuplicates=1
Input rows=11, unique orders=10, duplicates=1
Accepted=8, rejected=1, missingReference=1
Groups=4
HCM/USD/VIP: count=2 total=15.00
HCM/VND/RETAIL: count=2 total=150.00
HCM/VND/VIP: count=2 total=280.00
HN/VND/RETAIL: count=2 total=90.00
Currency VND=520.00 USD=15.00
Reference conflict detected: PASS
Map vs Stream counting: PASS
Reconciliation: PASS
```

### 9.1. Why Are There Four Groups?

`GroupKey(region,currency,segment)` has three dimensions. For the eight valid enriched orders:

| Key | Order IDs | Count | Sum |
| --- | --- | ---: | ---: |
| HCM/USD/VIP | o05, o10 | 2 | 15.00 USD |
| HCM/VND/RETAIL | o01, o03 | 2 | 150.00 VND |
| HCM/VND/VIP | o02, o08 | 2 | 280.00 VND |
| HN/VND/RETAIL | o04, o09 | 2 | 90.00 VND |
| **Total** | **8 logical orders** | **8** | **Do not sum across currencies** |

The replayed `o02` adds no new contribution. `o06` is filtered because it is `CANCELLED`, not a data error. `o07` has a customer missing from the reference snapshot; the code counts `missingReference` and **does not guess a segment**.

### 9.2. Why Does `process` Retain the accepted List?

In the demo, `accepted` enables an **independent Stream API oracle** to cross-check counts. Its memory cost is roughly `O(N_accepted)`, alongside the maps. A production pipeline needing only count/sum can omit that list, keeping auxiliary memory near `O(K + K_customer + D)`, where D is the retained dedup identity count.

**Do not cite the demo's memory footprint as evidence that grouping retains raw records.** `groups` itself holds summaries proportional to K; the demo intentionally keeps the accepted list for verification.

### 9.3. Why Are Identical Reference Duplicates Handled Differently from Conflicts?

Two identical c1/RETAIL rows may represent a harmless reload from source replay; the sample policy keeps one copy and increments `identicalDuplicates`. Two rows c1/RETAIL and c1/VIP **contradict** each other because a single-valued index cannot tell which one is valid.

Production must resolve by source authority, revision, valid-from timestamp, or priority if differing records represent valid versions. Never assume file order equals “latest version” when files may be merged or replayed out of order.

### 9.4. IDs and Namespaces in the Example

The program assumes `orderId` is unique across the given input. With multiple tenants or sources, the dedup key needs an adequate namespace, such as `(tenantId,orderId,revision)`. A new corrective revision must not be silently dropped due to duplicate `orderId`; matching correction/retraction logic is required.

The `customersById` index assumes c1 is unique across the whole reference table. If customer IDs are unique only per tenant, the index must become `Map<CustomerKey, Customer>` with `CustomerKey(tenantId,customerId)`.

## 10. Reconciling to Know Map Is Grouping Properly

For the 11 input rows in the demo:

\[
11 = 8_{\mathrm{accepted}}
+1_{\mathrm{rejected}}
+1_{\mathrm{missingRef}}
+1_{\mathrm{duplicateReplay}}.
\]

Within the set of valid enriched orders, each order contributes to **exactly one** group:

\[
\sum_{g\in\mathrm{groups}} \mathrm{count}(g)=8.
\]

Per currency:

\[
\mathrm{VND}=150+280+90=520,\qquad
\mathrm{USD}=15.
\]

Never fabricate a currency-less “total revenue = 535.” Group averages can take `sum/count` under a scale/rounding policy—never average the four group averages to infer the overall order average.

### When Must the Count Equation Change?

- **One-to-many join:** one order can yield multiple outputs; post-join row counts can exceed input count.
- **`flatMap`:** one input can yield 0..n outputs.
- **Sliding windows:** one event can contribute to multiple windows.
- **Correction:** a new revision replaces an old contribution rather than adding an independent event.
- **Top-K:** output shows only selected groups; reconcile against evaluated candidates, not output rows alone.
- **Cross-partition dedup:** raw message count does not equal unique logical event count.
- **Retries:** processing attempt count can exceed logical input count.

Therefore explicitly label metrics as `inputRows`, `logicalOrders`, `acceptedContributions`, `groupEntries`, and `outputRows`—never a generic `processedCount`.

## 11. Single-Valued vs. Multi-Valued Maps: 1:1, 1:n, and n:n Relationships

### 11.1. Single-Valued Index for Many-to-One Joins

`Map<CustomerKey, Customer>` fits when each customer key has at most one valid record in the snapshot. Each order looks up at most one customer.

**Cardinality contract:** on lookup match, one order emits one enriched record. On miss, follow unmatched/quarantine/left-join policy.

### 11.2. Multi-Valued Index When One Key Has Multiple Records

```java
record Contact(String customerId, String channel, String address) {}

Map<String, List<Contact>> contactsByCustomer = new HashMap<>();

for (Contact contact : contacts) {
    contactsByCustomer
        .computeIfAbsent(
            contact.customerId(),
            ignored -> new ArrayList<>()
        )
        .add(contact);
}

List<Contact> matches = contactsByCustomer
    .getOrDefault("c1", List.of());
```

This is a contextual snippet: `contacts` must be declared. If a customer has three contacts, joining one order to contacts can emit **three output rows**. Summing `order.amount` across all three rows afterward triples revenue.

### 11.3. n:n Joins Can Explode Row Counts

Suppose a customer has 5 orders and 4 contacts; joining directly by customer emits 20 pairs. That is right for an **n:n join**, yet wrong for “total revenue of the 5 orders.”

When you need one row per order, select a single canonical contact by priority/revision before joining. When every order-contact pair is needed, measure `fanout` and treat 20 rows as pair count rather than unique order count.

### 11.4. `toMap` and Duplicate Keys

```java
Map<String, Customer> index = customers.stream()
    .collect(Collectors.toMap(
        Customer::customerId,
        java.util.function.Function.identity()
    ));
```

If duplicate keys occur, the two-argument `toMap` overload **throws an exception**. That is usually better than silent overwriting when uniqueness is required. When equivalent duplicates are allowed, use the overload with a merge function and conflict checks; when multiple values are valid, use `groupingBy`.

### 11.5. `Map.putIfAbsent` Is Not a Version Resolver

When the same ID arrives with revisions 1, 2, 3, a current-state index must select the winner by **authoritative revision/timestamp and tie-breaker**. Keeping merely the first or last arrived depends on source/worker ordering and may not reproduce on replay.

## 12. Multi-Dimensional Composite Keys: Time, Currency, and References

In real data, keys may look like:

```text
(tenantId, region, currency, customerSegment, windowStart, ruleVersion)
```

Not every dimension is always required, yet omitting any one requires proving it does not affect the business question.

### Event-Time Windows

```java
import java.time.Instant;

record WindowKey(
    String tenantId,
    String currency,
    Instant windowStart
) {}

static Instant tumblingWindowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    long start = Math.floorDiv(seconds, 300L) * 300L;
    return Instant.ofEpochSecond(start);
}
```

This snippet belongs inside a class. `Math.floorDiv` handles pre-epoch negative timestamps more accurately than truncated integer division. This fixed 300-second UTC-epoch window is not automatically equivalent to business days or local calendars with DST.

An event at 10:04:59.999 belongs to `[10:00,10:05)`, while 10:05:00 belongs to the next window. **Never use processing time** to “fix” late events after replay; preserve the source's event time per policy.

### Point-in-Time References

A `customerId` might upgrade from RETAIL to VIP on the 15th. If historical reporting needs the segment **at order occurrence time**, a current-state `Map<String,Customer>` is insufficient.

You can use:

```java
Map<String, NavigableMap<Instant, CustomerVersion>>
    historyByCustomer = new HashMap<>();

CustomerVersion asOf(
    String customerId, Instant eventTime
) {
    var versions = historyByCustomer.get(customerId);
    if (versions == null) return null;
    var row = versions.floorEntry(eventTime);
    return row == null ? null : row.getValue();
}
```

This is an **API illustration**; `CustomerVersion` and the method must be defined in a class. For interval validity, you must also check `validTo`, deletions, and version sources. `floorEntry` only finds the version starting no later than `eventTime`, without verifying whether that version is still valid.

### Never Mix Reference Table Versions

If worker A enriches against customer snapshot v7 and worker B against v8, `Map.merge` across partials can yield skewed or irreproducible group totals. Pin `referenceVersion` or enforce a uniform as-of rule before merging. Corrections may require retracting prior contributions and applying them to the new group.

## 13. Stream API and `Collectors`: Picking the Right Downstream

Common patterns:

| Need | Stream API | Final State |
| --- | --- | --- |
| List per key | `groupingBy(keyFn)` | `Map<K,List<T>>`, may retain O(N) |
| Count per key | `groupingBy(keyFn, counting())` | `Map<K,Long>` |
| Integer sum | `groupingBy(keyFn, summingLong(valueFn))` | `Map<K,Long>`; watch for overflow |
| Decimal sum | `groupingBy(keyFn, reducing(BigDecimal.ZERO, amountFn, BigDecimal::add))` | `Map<K,BigDecimal>` |
| Binary partition | `partitioningBy(predicate)` | `Map<Boolean,List<T>>` or downstream |
| Build 1:1 index | `toMap(idFn, identity())` | `Map<K,T>`; duplicates throw without merge |
| Flatten and group | `flatMap(...).collect(groupingBy(...))` | Post-fan-out contribution count |
| Sort groups | `entrySet().stream().sorted(...)` | Deterministically ordered output view |

### `groupingBy` with `BigDecimal` Sums

```java
Map<String, BigDecimal> byCurrency = orders.stream()
    .filter(o -> o.status().equals("PAID"))
    .collect(Collectors.groupingBy(
        Order::currency,
        Collectors.reducing(
            BigDecimal.ZERO,
            Order::amount,
            BigDecimal::add
        )
    ));
```

This snippet neither joins nor deduplicates; it merely illustrates the per-currency collector on an already appropriate dataset. With sources containing replays, deduplicate first **within the proper scope**; with multiple currencies, never collapse into unitless numbers.

### Custom Collector for Multi-Field Summaries

You can build `Collector.of` with a mutable accumulator providing:

- A supplier creating **fresh state per collector instance**.
- An accumulator accepting one event.
- A combiner merging two non-overlapping states.
- A finisher producing an immutable result.

Never return a single program-wide shared `static MutableSummary`. With parallel streams, the combiner must obey collector contracts; never mark `CONCURRENT` unless the accumulator is thread-safe. **Correct merge logic** matters far more than brief lambdas.

### `groupingByConcurrent`

`Collectors.groupingByConcurrent` uses a concurrent map suited to parallel pipelines, yet does not automatically guarantee atomic aggregate snapshots, source exactly-once semantics, or output ordering. When a downstream collector holds mutable lists/state, understand the collector's synchronization guarantees and never expose accumulators externally before `collect` finishes.

## 14. Output Ordering and Top-K After Grouping

A `HashMap` offers no guaranteed iteration order. If a report ranks groups by revenue:

```java
List<Map.Entry<GroupKey, Summary>> ranked =
    new ArrayList<>(groups.entrySet());

ranked.sort(
    Comparator
        .<Map.Entry<GroupKey, Summary>, BigDecimal>
            comparing(e -> e.getValue().total())
        .reversed()
        .thenComparing(e -> e.getKey().region())
        .thenComparing(e -> e.getKey().currency())
        .thenComparing(e -> e.getKey().segment())
);
```

This is a snippet; `groups` must be in scope. The comparator sets **tie-breakers** so output is reproducible when totals tie.

With K groups, full sorting takes roughly `O(K log K)`. If only top-T is needed with small T, a bounded heap takes roughly `O(K log T)` with a suitable comparator, followed by sorting the final T entries. You do not need to sort N raw records when ranking aggregated groups.

### Map Order and Source Order Are Not the Same

When printing by group, each output row no longer corresponds to a single raw event. `LinkedHashMap` preserves **key insertion order**, not the full event ordering history. To audit event order within a partition, retain source positions/sequences and a separate output mechanism rather than inferring from a grouping map.

## 15. Complexity and Memory: N, M, K, E

Let:

- `N`: number of orders/events in scope.
- `M`: number of customer reference rows.
- `K`: number of unique group keys.
- `K_r`: number of unique reference keys.
- `D`: number of order IDs retained for dedup.
- `E`: number of enriched outputs after join, including fan-out if any.
- `L`: hash/equals/serialization cost of a long or complex key.

Under good hashing, bounded key/value sizes, and roughly constant-time summary updates:

| Operation | Expected Time | Primary Auxiliary Memory |
| --- | --- | --- |
| Count by region via `HashMap.merge` | `O(N)` | `O(K)` |
| Default `groupingBy(key)` keeping lists | `O(N)` | `O(N+K)` references |
| `groupingBy(key,counting())` | `O(N)` | `O(K)` |
| Index reference `HashMap<Id,Ref>` | `O(M)` | `O(K_r)` |
| Nested-loop lookup per order | `O(NM)` | May be small if outputs aren't retained |
| Hash-index join 1:1 or many-to-one | `O(N+M)` | `O(K_r)` + output if materialized |
| Hash-index join with fan-out | `O(N+M+E)` | `O(K_r+E)` if materialized |
| Dedup via `HashMap<Id,Fingerprint>` | `O(N)` expected | `O(D)` |
| Group and sum money | `O(N)` expected | `O(K)` for summary map |
| Sort K groups | `O(K log K)` | Depends on algorithm and copy |
| Top-T via heap | `O(K log T)` | `O(T)` |
| `TreeMap` lookup/update | `O(log K)` per op | `O(K)` |

These numbers **exclude** full deserialization, HTTP, disk, GC, network, complex key hashing, and duplicate state elsewhere. `HashMap` expected Big-O relies on hash distribution/collisions; never treat “O(1)” as a worst-case SLA.

### When Maps Stop Being Cheap

- `K≈N`: almost every event creates its own group; local grouping barely reduces row count.
- Values are large `List<Event>` or `Set<eventId>`: auxiliary memory stays O(N).
- Keys hold huge strings: hash/equals are not truly O(1) in bytes.
- Reference table is huge: index exceeds heap and needs an on-disk state store/DB/index.
- Hot key: one key receives most events, raising contention/sequential processing pressure.
- GC/rehashing: excessive entry/map allocations increase pause latency.
- Retries: without dedup, code adds accurately yet counts wrong logical contributions.

## 16. Batch: Indexing, Chunking, and Publishing Clean Data

Batch processing normally has finite input snapshots; you can index references once and process multiple chunks:

```text
Read reference snapshot vN
 → Validate uniqueness & build Map<ID, Reference>
 → For each order chunk:
      parse/normalize
      dedup/resolve revision
      index lookup & join
      groupBy key → Summary
      stage partial result
 → Merge partial summaries
 → Reconcile count/amount
 → Publish manifest/report
```

### Do Not Keep All Chunks in One Unbounded Map

With tens of millions of group keys, keeping one `HashMap` until job end can OOM. You can:

- Flush partials by key/byte thresholds.
- Partition by hash key.
- Spill sorted runs or grouped partials to disk.
- Merge hierarchically using summaries with valid merge laws.
- Enforce quotas and backpressure instead of ingesting unboundedly.

When partials hold `count,sum`, merging works cleanly; if they hold rounded `avg` without `count`, results can be wrong. If summaries receive corrections/revisions, retain enough information to retract old contributions.

### Every Batch Needs One Consistent Reference Snapshot

If the customer index changes between chunk 1 and chunk 2, the same customer could receive different segments, breaking reproducibility. Pin `referenceVersion` or perform as-of joins by event time with explicit metadata. When a reference lacks a key, report unmatched per contract; **never default to VIP/RETAIL just to fill rows**.

### Stage Before Publishing

An in-RAM `Map` or newly written part files do not mean the report is published. Validate manifests, uniqueness, and amounts, then commit the output version per storage semantics. Retrying a chunk must never double-add the same source range's summary.

## 17. Streaming: Map Becomes Keyed State Needing Checkpoints and TTL

Streaming has no universal “end.” An in-process `Map<GroupKey,Summary>` kept forever grows with active key-windows.

Typically required state fields:

```text
(key, windowStart) → (count, sum, min, max, stateVersion)
(eventId/revision) → dedup/resolution state
(sourcePartition)  → source progress / checkpoint
```

Real systems use a keyed state backend rather than a bare Java `HashMap`. Consider:

- **Event time:** group into windows by source timestamp, not callback execution time.
- **Watermark:** triggers emission as event time advances.
- **Allowed lateness:** can late events update already-emitted windows?
- **TTL:** when can state be cleaned up without breaking replay/correction?
- **Checkpoint:** offsets, keyed state, and sink publications must align.
- **Idempotency:** replaying an event must not increment count/sum again.
- **Backpressure:** slow sinks inflate queues/state; enforce bounds.
- **Hot keys:** one dominant key bottlenecks execution even when total key count is small.

### Do Not Substitute `ConcurrentHashMap` for Checkpoints

A concurrent map only coordinates multi-threaded access/updates safely; it does not persist across process crashes, align offsets with state, or execute atomic sink transactions. If the source acks before map state is durably persisted, crashes lose contributions.

### Snapshots vs. Deltas When Emitting Groups

A window emits `sum=100`, then a late event raises it to `sum=120`. If the sink expects **snapshots**, you must **upsert version 2=120** or emit a `+20` delta per protocol. Adding both 100 and 120 into 220 is wrong.

Similarly, a customer switching RETAIL → VIP can require subtracting from the old group and adding to the new one; additive `Map.merge` alone cannot perform corrections.

## 18. Distributed Processing: Local Map, Shuffle, and Global Map

Each worker can pre-aggregate locally before shipping over the network:

```mermaid
flowchart LR
    I["N events, P source partitions"] --> L["Local Map&lt;K,Summary&gt;"]
    L -->|Partials by key| H["Shuffle / keyBy"]
    H --> G["Global Map&lt;K,Summary&gt; / keyed state"]
    G --> V["Validate &amp; publish"]
```

If worker i has `Nᵢ` events and `Kᵢ` local keys, flushing once per worker emits roughly `ΣKᵢ` partials rather than N raw events. When `Kᵢ≪Nᵢ`, shuffle traffic drops sharply; when `Kᵢ≈Nᵢ`, local maps may add CPU/RAM without shrinking network volume.

### Per-Key Merging Needs Mathematical Properties

An additive `(sum,count)` summary merges cleanly by group:

\[
\operatorname{merge}(
  \operatorname{local}(D_1),
  \operatorname{local}(D_2)
)
=\operatorname{aggregate}(D_1\uplus D_2),
\]

provided the two sets of **logical contributions** are non-overlapping, share key/rule/reference versions, and operations satisfy required algebraic laws.

Adding normalized `BigDecimal` values in the same currency is associative; rounding per partition, however, can diverge from rounding globally. Floating-point `double` sums vary with merge-tree shape.

### Retries Can Double-Count Partials

Worker A emits partial `(HCM,count=10,sum=1000)` and crashes before ack. Worker A' reruns the same source range and emits an identical partial. If the global reducer `merge`s both, the result becomes count 20 / sum 2000. **Associativity and commutativity do not imply idempotency.**

You need logical contribution IDs carrying `job/partition/range/epoch`, checkpoints, deduplication/upserts, or transactional merges. A fresh `attemptId` never grants permission to count the same data twice.

### Key Skew and Partitioning

When one tenant/region receives 80% of events, its group key becomes a hot key. You can pre-aggregate locally, salt/shard and merge later for mergeable state, or isolate tenants. Yet never mix keys across tenants, and always verify **each event contributes once**.

## 19. Concurrency: A Thread-Safe Map and a Correct Algorithm Are Two Separate Things

`HashMap` is unsafe for unsynchronized concurrent updates. Example:

```java
// COUNTEREXAMPLE: multiple threads mutating HashMap together.
Map<String, Long> counts = new HashMap<>();
events.parallelStream().forEach(e ->
    counts.merge(e.region(), 1L, Long::sum)
);
```

This can lose updates, corrupt results, or violate contracts. One remedy is using proper collectors/parallel reductions so each task uses a private accumulator before merging. Or use `ConcurrentHashMap` intentionally:

```java
ConcurrentHashMap<String, LongAdder> concurrent =
    new ConcurrentHashMap<>();

events.parallelStream().forEach(e ->
    concurrent
        .computeIfAbsent(
            e.region(),
            key -> new LongAdder()
        )
        .increment()
);
```

This snippet requires importing `java.util.concurrent.ConcurrentHashMap` and `java.util.concurrent.atomic.LongAdder`. `LongAdder` handles high-contention counting well, yet **reading the whole map while threads update is not an atomic snapshot**; `sum()` does not act as a cross-key barrier. For consistent final results, wait for completion/barrier or use a snapshot protocol.

### `ConcurrentHashMap.merge` and Remapping Functions

`ConcurrentHashMap.merge` provides atomic per-key updates per implementation contract. However, remapping functions must be short, deterministic, free of blocking I/O or external side effects, and must never recursively update forbidden parts of the same map. **Never call remote APIs inside `compute/merge`** to avoid holding bin locks and causing unpredictable stalls.

### Mutable Values Are Not Automatically Thread-Safe

`ConcurrentHashMap<K,ArrayList<V>>` still holds non-thread-safe `ArrayList` values if multiple threads `add` concurrently. When collecting multiple values, use locally combining collectors, properly contracted concurrent queues/lists, or key/partition ownership. Never rename the map class and assume the entire object graph is thread-safe.

### State Ownership

Keep a temporary map **scoped to one run** without sharing across requests/runs. If job A's accumulator is reused by job B via a cache/static field, results bleed together. When publishing snapshots, emit immutable DTOs/defensive copies; never expose a live mutable map to consumers who observe shifting data.

## 20. Nulls, Missing References, and Conflicts Require Explicit Decisions

Suppose an order references `customerId=c9` absent from the current customer table.

Several business policies exist:

| Policy | Meaning | When Appropriate |
| --- | --- | --- |
| **Inner join** | Omit from primary enriched output | Reports count only rows with valid references; must reconcile unmatched |
| **Left join** | Keep order, mark `customer=null/UNKNOWN` | Output schema permits missing enrichment; never guess segments |
| **Quarantine** | Store order pending fix/reference arrival | Strict data quality requirements |
| **Retry reference** | Wait for delayed reference snapshot | Only with evidence of incomplete reference and bounded deadline |
| **Fail batch/stage** | Do not publish incomplete output | Every order strictly requires a customer |
| **Fallback reference** | Use another version per contract | Only when version/validity and audit rules are specified |

Avoid:

```java
Customer customer = index.getOrDefault(
    order.customerId(), new Customer("unknown", "RETAIL")
);
```

when the contract forbids defaulting to RETAIL. Output looks complete yet skews segment breakdowns.

### Missing Is Not Infrastructure Failure

If `index` was built from a verified complete snapshot and `get` returns null, that is an **unmatched lookup** on that snapshot. If snapshot loading failed halfway due to a DB timeout, null results from an incomplete map **do not prove** the customer is absent.

Thus index construction needs `referenceVersion`, source completeness, count/checksum/schema validity metadata; publish the index for joining only after passing validation gates.

### Identical Duplicates Still Need Counting

Reference data with two identical rows may be deduplicated per policy. Never ignore all duplicates blindly regardless of payload: the same customer ID with two different segments indicates versioning or serious data corruption. Track `duplicateEquivalent` and `conflictCount` with reasons rather than checking index size alone.

## 21. Failures and Recovery When Using Map

An in-RAM map can hold accurate summaries right now, yet vanish when the process dies. Distinguish the milestones:

```text
FETCHED input
 → VALIDATED / NORMALIZED
 → LOOKUP / GROUPED IN MEMORY
 → RESULT STAGED
 → SINK COMMITTED
 → SOURCE ACKNOWLEDGED
```

**Grouped in memory does not mean sink committed.** If the source acks right after `Map.merge` without checkpoints/transactions, crashes lose state and the source may never redeliver those contributions.

### Handling Failures at Each Stage

| Step | Failure | Typical Safe Policy |
| --- | --- | --- |
| Parse | Invalid amount | `FAILED_DATA` / quarantine per contract |
| Normalize key | Unnormalizable region | Stable reason, never silently default |
| Build index | Duplicate reference conflict | Fail or apply explicit version resolver |
| Reference fetch | DB timeout | Retry/backpressure within budget; never treat as missing |
| Lookup | Key absent in complete snapshot | Unmatched/left join/quarantine |
| Aggregate | `Math.addExact` overflow or invariant failure | Halt scope, investigate; never emit wrong sums |
| Sink write | Timeout after request | `COMMIT_UNKNOWN`; query operation or idempotent retry |
| Checkpoint | State not durably persisted | Never ack past pending contributions |
| Replay | Same eventId at different offset | Dedup by logical identity/namespace |
| Correction | New revision alters amount/segment | Retract old/add new or upsert version |

### Never Catch Everything and Ack Blindly

A dangerous pattern:

```java
try {
    groups.merge(key, summary, Summary::merge);
    sink.write(groups);
} catch (Exception e) {
    log.warn("Bad record", e);
}
source.acknowledge(offset);
```

This is a counterexample. Database failures or aggregation bugs are not isolated bad-record errors; unconditional acking loses events. Track per-record/per-range state, verify commits, and advance checkpoints monotonically.

## 22. Testing Maps: Logical Correctness Over Absence of Exceptions

Tests must use targeted datasets proving grouping, counting, and joining correctness:

| Test | Setup | Expected |
| --- | --- | --- |
| Empty input | Zero orders | Empty group map; no synthetic groups |
| Empty reference | Valid PAID orders | Unmatched/quarantine per policy; never synthesize customers |
| Single key | N orders sharing key | Count=N, right sum, K=1 |
| N unique keys | Distinct key per order | K=N; state/cost measured |
| Equivalent duplicate reference | Repeated c1/RETAIL | One index entry, duplicate metric increments |
| Conflicting duplicate reference | c1/RETAIL and c1/VIP | Conflict detected or resolved by version |
| Identical duplicate order | o02 replay | One logical contribution, no double money |
| Conflicting duplicate order | Same o02 ID, different amount | Conflict detected, never silently dropped/overwritten |
| CANCELLED status | Valid non-paid order | REJECTED, excluded from revenue |
| Different currencies | USD and VND in same region | Separate groups and totals per currency |
| Case/space differences | `" hcm "` and `"HCM"` | Same canonical key |
| Different tenants, same ID | tenant-A/c1 and tenant-B/c1 | References/keys never cross-contaminate |
| Null field | Null customer ID | Explicit validation data error |
| Map with null value | `get` and `containsKey` | Exact absent vs. null-mapping semantics |
| Hash collision | Two distinct keys sharing hash | Map still distinguishes via equals |
| Mutable key | Mutate list key after `put` | Test flags anti-pattern; replace with record |
| One-to-many reference | One order matching multiple contacts | Expected fan-out or 1-selection policy |
| Inner vs. left join | Missing reference | Decisions/row counts match policy |
| Default groupingBy | Large N, small K | Recognize List retains N references |
| Counting downstream | Large N, small K | State scales with K, accurate counts |
| `Map.merge` overflow | Counts near Long.MAX_VALUE | Explicit failure, no silent wrap |
| `BigDecimal` scale | Amount with 3 decimals | Rejected/rounded per policy |
| Average from partials | Uneven group counts | Exact `sum/count`, not avg-of-avgs |
| Sort ties | Two groups with equal totals | Deterministic output order by key |
| Concurrent updates | N updating threads | Barrier/collector/concurrent-safe path |
| Concurrent snapshot | Reader observing active state | Live snapshot not assumed atomic |
| Batch retry | Committed chunk replayed | Partial never summed twice |
| Late event | Window already emitted | Proper upsert/retraction and state TTL |
| Skewed reference versions | Workers on v7 and v8 | Never blindly merge into same group |
| Hot key | 80% input on one key | Skew and backpressure observed |
| Source ack failure | Sink committed, ack lost | Idempotent replay, no double count |
| Disk/state quota full | K exceeds budget | Explicit backpressure/spill/fail, no silent drop |

### Invariant 1 — Every Input Classified Exactly Once per Contract

For a finite snapshot and mutually exclusive status buckets:

\[
N_{\mathrm{raw}}
=N_{\mathrm{accepted}}
+N_{\mathrm{rejected}}
+N_{\mathrm{failedData}}
+N_{\mathrm{duplicate}}
+N_{\mathrm{pending}},
\]

when buckets are complete and non-overlapping. If data is still in-flight or expected source counts are unknown, add pending states or bound scope before applying the equation.

### Invariant 2 — Contributions Conserved Across Grouping

When every accepted event belongs to exactly one group:

\[
\sum_{k\in K}\mathrm{count}(k)
=N_{\mathrm{accepted}}.
\]

With fan-out, one-to-many joins, or sliding windows, the right-hand side is **post-fan-out contribution count**, not raw input count.

### Invariant 3 — Per-Currency Amount Totals

\[
\forall c,\quad
\sum_{\substack{k\in K\\currency(k)=c}}
\mathrm{sum}(k)
=
\sum_{\substack{e\in accepted\\currency(e)=c}}
\mathrm{amount}(e).
\]

With corrections, reconcile against the final logical contribution set; never sum both old and new revisions.

### Invariant 4 — Lookups Preserve Relationships and Versions

A many-to-one inner join yields one output per matched input when the key index is unique and references belong to the pinned snapshot. Unmatched rows carry reasons; reference duplicates/conflicts are flagged. Historical references require event-time/validity lookups.

### Invariant 5 — Replays Leave Final Results Unchanged

Re-running the exact same logical input snapshot, rule version, and reference version never increases committed sink contributions. Local `HashSet`/`HashMap` covers only a single RAM scope; production requires durable deduplication/transactions/checkpoints with matching retention.

## 23. Observing Performance and Correctness of Maps

Useful metrics:

| Metric | Why It Matters |
| --- | --- |
| `input_records_total` | Raw records per snapshot/epoch scope |
| `unique_business_events_total` | Logical events after dedup |
| `duplicate_replay_total` | Redeliveries flagged as replays |
| `duplicate_conflict_total` | Same ID with conflicting payload/version |
| `reference_rows_total` | Source reference row count |
| `reference_unique_keys` | Index cardinality |
| `reference_duplicate_equivalent_total` | Content-identical duplicate reference rows |
| `reference_conflict_total` | Reference keys with conflicting values |
| `reference_lookup_hit_total` | Successful lookups |
| `reference_lookup_miss_total` | Unmatched rows in complete snapshot |
| `reference_lookup_error_total` | Dependencies/indexes unable to look up reliably |
| `group_key_count` | Summary state cardinality |
| `group_count_conservation_gap` | Gap between accepted contributions and sum of groupCounts |
| `amount_reconciliation_gap_by_currency` | Post-aggregation revenue discrepancy |
| `map_state_bytes` | Actual memory footprint of state/maps |
| `hash_collision_observed` (if measurable) | Assesses abnormal key/hash distribution |
| `gc_pause_seconds` and `allocation_rate` | Impact of object/map allocations |
| `join_fanout_ratio` | Detects joins multiplying rows unexpectedly |
| `hot_key_fraction` | Share of events hitting the hottest key |
| `checkpoint_lag` | Unconfirmed progress window |
| `retry_attempts_total` | Retry executions, not new events |
| `state_ttl_evictions` | Tracks evicted state entries |
| `spill_bytes` and `queue_depth` | Resource pressure under high K |

Never attach raw `customerId` or `orderId` values as time-series metric labels; that creates unbounded cardinality in observability backends. Keep detailed IDs in access-controlled audit logs with appropriate retention.

### Benchmarking Key Distributions Properly

Benchmark across three workloads:

1. **Small K, large N:** 1 million orders with only a few hundred group keys. Summary maps significantly compress data.
2. **K≈N:** nearly one group per order. Maps become overhead and require quotas/spilling.
3. **Single hot key:** 80% of orders share one region/tenant/window. CPU and worker load skew even when K is small.

Measure **committed** throughput, p95/p99 latency, peak heap/GC, lookup hits/misses, shuffle bytes, checkpoint duration, and correctness. Never benchmark artificial tight loops calling `put`/`merge` per second and treat that as pipeline throughput.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `put` to count | Keeps only last value, does not increment | `merge` or `compute` with proper addition |
| Using `put` when indexing references | Silently overwrites duplicates/conflicts | `putIfAbsent` + conflict/version policy |
| Using `hashCode` as ID | Collisions merge unrelated data | Full identity/equals |
| Mutable keys | Lookups fail after key mutates | Immutable records/components |
| Omitting currency from group keys | Mixes monetary units | Include currency or convert per policy |
| Omitting tenant from lookup keys | Cross-tenant customer mix-ups | Namespaced composite keys |
| Using `getOrDefault` to mask nulls | Conflates absent with mapped-to-null | Forbid null values or return typed lookup result |
| Default `groupingBy` when only count needed | Retains all raw rows, bloats RAM | `counting()` or custom accumulator |
| Averaging partial averages | Wrong averages when counts differ | Merge `(sum,count)` then finalize |
| Taking global top-1 of local top-1s | Drops true overall highest-sum key | Keep full partials/upper bounds |
| Dropping inner-join misses unmeasured | Silent revenue loss | Counters/quarantine/explicit policy |
| Summing order amounts after 1:n join | Multiplies revenue | Allocate/attribute or pre-aggregate with proof |
| Treating lookup timeout as NOT_FOUND | Drops valid rows on infra blips | Separate errors from missing |
| Sharing `HashMap` across parallel Stream | Races/lost updates | Per-task collectors or concurrent-safe state |
| `ConcurrentHashMap<K,ArrayList<V>>` | List values remain non-thread-safe | Ownership/collectors/safe values |
| Relying on `HashMap` order | Non-reproducible CSVs/tests | Sort entries with tie-breakers |
| Using in-RAM map for permanent dedup | Crashes forget IDs, replays double-count | Durable state/idempotency/checkpoints |
| Adding snapshot versions together | Multiplies numbers on correction | Versioned upsert/retraction/delta |
| Unbounded keys/windows | OOM/oversized state | Quotas/TTL/spill/backpressure |
| Replacing event time with processing time | Wrong windows on late data | Retain source timestamps and late-data policy |
| Equating `processed` with `published` | Reports expose incomplete/half-written data | Transactions/manifests + reconciliation |
| Catching all exceptions and acking | Loses records on bugs/infra failures | Classify failures and checkpoint only durable effects |

## 25. Practice Exercises

A DATA_PROCESSING platform receives **two sources**:

- **Orders:** `tenantId, orderId, revision, customerId, status, region, currency, amount, eventTime`.
- **Reference Customers:** `tenantId, customerId, segment, validFrom, validTo, referenceVersion`.

The order source contains replays and corrections; the same `orderId` may appear across partitions; the customer table tracks segment-change history. You must build an order count/amount report by `(tenantId,region,currency,segment,5-minute-window)`, permit late events, and publish a validated result snapshot.

Complete the following:

1. **Define keys** for dedup, customer lookup, reference history, and aggregation. Explain why `customerId` alone is insufficient.
2. Choose `HashMap`, `TreeMap`, `LinkedHashMap`, or a multi-value index for each purpose; state ordering/update semantics.
3. Write Java 17 using `Map.merge` to count PAID events by region and `Map<GroupKey,Summary>` to sum `BigDecimal` by currency without retaining raw lists when only aggregates are needed.
4. Define an immutable `record GroupKey`, normalize region/currency, and test `equals/hashCode` with content-identical keys.
5. Build a customer index by `(tenantId,customerId)`, detecting equivalent duplicates and conflicting revisions.
6. Use `NavigableMap.floorEntry(eventTime)` to locate the effective reference record; add `validTo` and source version checks.
7. Classify lookups into `FOUND`, `NOT_FOUND`, `REFERENCE_UNAVAILABLE`, and `VERSION_CONFLICT`; never turn timeouts into missing.
8. Create an example where customer c1 has two contacts and explain how a one-to-many join can multiply rows/revenue.
9. Use `Collectors.groupingBy(..., counting())` as an oracle against the `Map.merge` loop; note the overhead of default `groupingBy`.
10. Construct three datasets: large N/small K, K≈N, and hot key; estimate memory and throughput, then benchmark.
11. Handle the same `(tenantId,orderId,revision)` arriving twice identically and arriving with different amounts; what policy prevents double-counting?
12. Handle a correction changing amount and segment after a window report was emitted; design upserts/retractions and output versioning.
13. Split data across four workers, aggregate locally then merge globally; prove the conditions under which two-stage aggregation matches direct aggregation.
14. Design bounded state/maps and checkpoints so source replays after worker crashes do not double revenue.
15. Experiment with `parallelStream`; compare per-task collectors and `ConcurrentHashMap` against an unsynchronized shared `HashMap`; verify results after the barrier.
16. Test empty input, null keys, duplicate keys, hash collisions, lookup misses, join fan-out, overflow, currencies, late events, reference version changes, and checkpoint lag.
17. Design a dashboard tracking `reference_lookup_miss`, `group_key_count`, `hot_key_fraction`, `state_bytes`, `amount_gap`, `replay_total`, and `checkpoint_age`.
18. Write a short *decision record*: when to use an in-memory Java Map vs. moving to a state store/DB/on-disk index, and what consistency guarantees are required.

**Completion criteria:** a reviewer must be able to confirm **properly scoped keys, valid reference snapshots, resolved duplicates/conflicts, unmultiplied contributions, currency-reconciled groupings/amounts, and recoverable state/progress across retries**.

## Key Takeaways

**`Map` turns grouping, counting, and lookup problems into key-based operations**: `merge` for incrementing counts/sums, `computeIfAbsent` for multi-valued lists, `putIfAbsent` for catching reference conflicts, `get` for lookups, and `Collectors.groupingBy`/`counting` for Stream API grouping. Pick `HashMap` for expected fast updates/lookups, `TreeMap` for range/as-of queries, `LinkedHashMap` for intentional insertion order, and appropriate concurrent maps/collectors when multiple threads participate.

In DATA_PROCESSING, **correct Map mechanics are necessary, not the entirety of result guarantees**. Keys must be properly namespaced, immutable, and normalized; sources and reference tables must be versioned; duplicates/corrections need policies; one-to-many joins must reconcile fan-out; aggregated outputs must check counts and amounts per currency. Batch pipelines require staging/manifests, streaming requires window state/TTL/checkpoints, and distributed pipelines require partial identities/fencing and idempotent retries. **Publish numbers only when you can explain which key each record contributed to, how many times, under which reference snapshot, and what evidence proves the results hold after recovery.**

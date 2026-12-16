# Grouping, Partitioning, and Key-Based Indexing

Among collection transformations, `map` produces new values, `filter` selects elements, whereas **grouping**, **partitioning**, and **indexing** reorganize an entire collection around a criterion. For example, an e-commerce system needs to group orders by customer, separate priority orders from standard orders, and look up orders by ID.

```text
Input list:
O-100: customer C-A, priority
O-101: customer C-B, standard
O-102: customer C-A, standard

Group by customer:
C-A -> [O-100, O-102]
C-B -> [O-101]

Partition:
true  -> [O-100]
false -> [O-101, O-102]

Index:
O-100 -> Order(...)
O-101 -> Order(...)
O-102 -> Order(...)
```

These three structures are not interchangeable. Using a one-to-one index where one customer has multiple orders will force dropping or losing elements; using a one-to-many group for an identifier that must be unique can mask duplicate-key bugs.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. The core mindset is describing transformations from input values into new structures while keeping data boundaries immutable, leveraging higher-order functions, and reasoning about side effects. Examples use **Java 17+**, followed by a hands-on lab program and exercises with solutions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish grouping, partitioning, and indexing by **key–value multiplicity**.
2. Write `groupingBy` using pure value-based classifiers.
3. Write `partitioningBy` and understand why both Boolean groups always exist.
4. Build unique-key indexes with `toMap`/`toUnmodifiableMap`.
5. Recognize and handle duplicate keys per business policy rather than silently dropping records.
6. Build multimaps, multi-level groupings, and record-based composite keys.
7. Use downstream collectors to count, aggregate, project values, and filter within groups.
8. Distinguish upstream filtering before grouping from downstream `filtering`.
9. Freeze both outer Maps and inner Lists/Sets properly.
10. Account for `equals`, `hashCode`, `null`, ordering, and mutable keys.
11. Analyze associative merge operations and requirements for parallel execution.
12. Identify memory limits, index build costs, and single-use stream constraints.
13. Prevent overflow in integer sums and monetary calculations.
14. Write complete Java 17 code, JUnit 5 tests, and value-based property checks.

## 2. Three Data Cardinality Shapes

Given a finite collection \(X=[x_1,\ldots,x_n]\) and classifier \(k:T\rightarrow K\):

**Grouping** maps each key to multiple values:

\[
groupBy(k,X):Map<K,List<T>>.
\]

**Partitioning** uses a predicate \(p:T\rightarrow Boolean\) to split into two groups:

\[
partition(p,X):Map<Boolean,List<T>>.
\]

**Indexing** uses a unique identifier \(id:T\rightarrow K\):

\[
indexBy(id,X):Map<K,T>.
\]

| Requirement | Result Type | Java Collector |
| --- | --- | --- |
| One customer has many orders | `Map<String,List<Order>>` | `groupingBy` |
| Priority order or not | `Map<Boolean,List<Order>>` | `partitioningBy` |
| One order ID maps to one order | `Map<String,Order>` | `toMap` |
| Each tag holds many order IDs | `Map<String,List<String>>` | `flatMap` + `groupingBy` |

**Positional duplicates** are still preserved if the input contains repeated occurrences; these collectors do not run `distinct` automatically.

## 3. From Imperative Loops to Declarative Grouping

Given `orders` as a `List<Order>` where `Order` has accessor `customerId()`, manual accumulation looks like:

```java
Map<String, List<Order>> buckets = new HashMap<>();

for (Order order : orders) {
    buckets.computeIfAbsent(
        order.customerId(),
        unused -> new ArrayList<>()
    ).add(order);
}
```

Declaratively:

```java
Map<String, List<Order>> buckets =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

A collector may mutate Maps/Lists **internally** while accumulating; functional style does not forbid local VM mutation entirely. The critical boundary is never mutating the source or shared state, avoiding unexpected side effects in classifiers, and snapshotting outputs when an API exposes immutable data.

## 4. `groupingBy` Forms Groups by Key

```java
Map<String, List<Order>> byCustomer =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Example:

```text
C-A -> [O-100, O-102, O-105]
C-B -> [O-101, O-104]
C-C -> [O-103]
```

**What the basic overload does NOT promise:** no guaranteed concrete Map type, no automatic key sorting, no frozen Map or Lists, and no automatic deduplication.

The classifier `Order::customerId` is a **higher-order function passed into the collector**, yet not every lambda is pure. If a classifier queries a database or reads mutable global state, results depend on the environment and incur heavy I/O overhead.

Java's `groupingBy` rejects classifiers returning `null`; if missing keys have domain meaning, model absence with an explicit validated **domain key** or filter by policy beforehand.

## 5. Downstream Collectors Determine Each Group's Value Type

Instead of every group holding `List<Order>`, we pass a downstream collector:

```java
Collectors.groupingBy(classifier, downstream)
```

Counting example:

```java
Map<Status, Long> counts =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        ));
```

Keeping only IDs:

```java
Map<Status, List<String>> ids =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.mapping(
                Order::id,
                Collectors.toList()
            )
        ));
```

Using downstream `mapping`, the classifier still sees the **entire `Order`**, while buckets store only `String`s. Calling `map(Order::id)` before grouping would discard the `status` needed for classification.

In these snippets, `Status` and `Order` are domain types defined in the complete Java program later in this lesson.

## 6. `partitioningBy`: Two Buckets by Predicate

`partitioningBy` accepts a `Predicate<Order>`:

```java
Map<Boolean, List<Order>> byPriority =
    orders.stream()
        .collect(Collectors.partitioningBy(
            Order::priority
        ));
```

`byPriority.get(true)` is the priority group; `byPriority.get(false)` is the standard group. For a total predicate defined on all elements:

\[
|priority| + |ordinary| = |orders|.
\]

**Each occurrence belongs to exactly one side.** Two equal-payload records appearing twice in the source are still classified twice.

**Key takeaway:** `partitioningBy` always returns a Map containing both `true` and `false` keys, even on an empty source or when one bucket is empty.

```text
Input: []

partitioningBy(priority):
true  -> []
false -> []
```

This difference matters for reporting APIs required to display both "passed" and "failed" counts even when one side is zero.

## 7. Comparing `partitioningBy` and Boolean `groupingBy`

You could also write:

```java
Map<Boolean, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::priority
        ));
```

However, if only priority orders exist, `groupingBy` omits key `false`, whereas `partitioningBy` still binds `false` to an empty bucket.

- Use **partitioning** when both boolean sides are part of the contract.
- Use **grouping** when keys range over open domain values beyond a binary split.
- If four segments exist, use an enum/classifier instead of multiple predicates lacking precedence rules.

Do not hide counters, randomness, or DB queries inside the predicate; partitioning does not turn an effectful callback into a pure function.

## 8. `toMap`: One-to-One Indexing

```java
Map<String, Order> byId =
    orders.stream()
        .collect(Collectors.toMap(
            Order::id,
            Function.identity()
        ));
```

Each `Order` is indexed by `id`. Lookup:

```java
Order chosen = byId.get("O-100");
```

The two-mapper overload of `Collectors.toMap` **throws `IllegalStateException` on duplicate keys**. When IDs must be unique, this is a valuable **invariant guard**, not an error to suppress with an arbitrary merge function.

For a Map whose entries cannot be mutated through the Map API:

```java
Map<String, Order> unmodifiableIndex =
    orders.stream()
        .collect(Collectors.toUnmodifiableMap(
            Order::id,
            Function.identity()
        ));
```

`toUnmodifiableMap` does not make mutable `Order` values deeply immutable and guarantees no iteration order. In the lab, we use records with validated components for value snapshots.

### Index Construction Cost

Building an index traverses the source and allocates heap entries; with standard hash maps, stable-key lookups typically average near \(O(1)\), though \(O(1)\) is not guaranteed for every pathological input. For a one-off lookup of a single ID in a small list, a simple scan can be simpler.

## 9. Duplicate Keys: Error, Multimap, or Merge?

Duplicate keys do not always carry the same meaning:

1. **Violation:** two independent orders share an ID despite a uniqueness invariant.
2. **Valid multiplicity:** one customer owns many orders, requiring `Map<Customer,List<Order>>`.
3. **Multiple revisions:** two events sharing an ID represent versions; pick according to revision/sequence rules.

Example with merge:

```java
Map<String, Order> latest =
    events.stream()
        .collect(Collectors.toMap(
            Order::id,
            Function.identity(),
            (left, right) ->
                left.revision() >= right.revision()
                    ? left
                    : right
        ));
```

This snippet handles ties *poorly* when two payloads have **the same revision yet differing content**: the tie branch picks `left`. Production rules should either report a conflict or define a deterministic tie-breaker as part of the data model.

**Never write `(first, second) -> first` just to silence duplicate errors** if duplicates themselves indicate a bug that must surface.

## 10. Merge Operations, Associativity, and Parallel Combining

A merge function suited for parallel reduction/collectors should be associative over valid inputs:

\[
merge(merge(a,b),c)=merge(a,merge(b,c)).
\]

Choosing the highest revision is associative when revisions define a strict ordering and same-revision ties never conflict. Throwing on conflicting same-revision payloads prevents picking an arbitrary result.

By contrast, subtraction is not associative:

\[
(10-5)-2=3,\qquad10-(5-2)=7.
\]

Subtraction cannot blindly serve as a merge operation invariant under regrouping.

### Side Effects Inside Merge

Never log audits, send emails, or update databases inside `(left,right) -> merged`. Collectors invoke merge during key collisions and worker-state combining in unspecified orders and counts. Mandatory effects belong in a dedicated I/O layer with its own contract.

## 11. Grouping Is a One-to-Many Multimap

A customer can have multiple orders:

```java
Map<String, List<Order>> byCustomer =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

The result acts as a **multimap** via `Map<K,List<V>>`, even though Java SE lacks a dedicated `Multimap` interface.

Bucket types carry different semantics:

- `List<V>` preserves every occurrence and ordering per source/collector contract.
- `Set<V>` drops duplicates according to `equals`/`hashCode`.
- `SortedSet<V>` sorts by comparator and treats `compare == 0` as equal.

When processing event logs, two identical-payload events can still be two legitimate occurrences. Never swap `List` for `Set` arbitrarily just to shrink output.

### One Order with Multiple Tags

Suppose:

```text
O-100: [java, digital]
O-102: [java, export]

java    -> [O-100, O-102]
digital -> [O-100]
export  -> [O-102]
```

`groupingBy(Order::tags)` uses the **entire tag `Set` as one key**, rather than creating an entry per tag. To build a many-to-many index, explode each `Order` into `(tag, id)` pairs via `flatMap`, then group.

## 12. Composite Keys with Records

To group by both region and status:

```java
record RegionStatus(String region, Status status) {}

Map<RegionStatus, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            order -> new RegionStatus(
                order.region(),
                order.status()
            )
        ));
```

Records generate `equals` and `hashCode` across their components, fitting nicely when components have stable value semantics.

Avoid concatenating keys like `region + "|" + status`: raw values may contain the delimiter, escaping becomes fragile, and field types/names disappear.

## 13. Multi-Level Grouping with Downstream `groupingBy`

```java
Map<String, Map<Status, List<Order>>> nested =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.groupingBy(
                Order::status
            )
        ));
```

Expected structure:

```text
"VN":
    PAID      -> [O-100]
    PENDING   -> [O-101, O-105]
    CANCELLED -> [O-103]

"SG":
    PAID      -> [O-102, O-104]
```

Comparison against composite keys:

| Shape | Advantage | Trade-off |
| --- | --- | --- |
| `Map<RegionStatus,List<Order>>` | Direct lookup by key pair | No built-in hierarchy |
| `Map<Region,Map<Status,List<Order>>>` | Hierarchical region → status reporting | Must handle missing keys at two levels |
| `List<GroupSummary>` | Easy table/JSON export and sorting | Requires separate indexing for key lookup |

No single shape fits all queries. Ask whether consumers look up by composite key, drill down hierarchically, or render a flat summary list.

## 14. Downstream `counting`, `mapping`, and `reducing`

Count orders by status:

```java
Map<Status, Long> counts =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        ));
```

Extract IDs instead of full `Order`s:

```java
Map<Status, List<String>> ids =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::status,
            Collectors.mapping(
                Order::id,
                Collectors.toList()
            )
        ));
```

Sum amounts by region:

```java
Map<String, Long> totals =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.reducing(
                0L,
                Order::amountCents,
                Math::addExact
            )
        ));
```

`Math.addExact` throws `ArithmeticException` if a sum overflows `long`. By contrast, `Collectors.summingLong` uses regular `long` arithmetic and wraps silently on overflow. For money, standardize units, currency conversion/rounding rules when applicable, and overflow policies.

If sums can exceed `long`, use `BigInteger` or an appropriate monetary type. Never add VND and USD `long` amounts directly without conversion.

## 15. Filtering Before Grouping vs. Filtering Inside Each Group

Suppose customer C-C has only CANCELLED orders.

**Filter before grouping:**

```java
Map<String, List<Order>> paidA =
    orders.stream()
        .filter(o -> o.status() == Status.PAID)
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

Customers without PAID orders **do not appear** in the Map.

**Downstream filtering** (Java 9+):

```java
Map<String, List<Order>> paidB =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            Collectors.filtering(
                o -> o.status() == Status.PAID,
                Collectors.toList()
            )
        ));
```

Here, customer C-C retains an entry:

```text
paidA: no "C-C" key
paidB: "C-C" -> []
```

This is a **key-set semantics** difference, not just an optimization. If reports must show every active customer, keeping empty buckets helps; if only paying customers belong, upstream filtering is cleaner.

### Do Not Confuse with Partitioning

Filtering produces a subgroup per discovered key. Partitioning splits every element into **two boolean groups**. Both solve different questions.

## 16. `flatMapping`: One Element Contributes Multiple Key–Value Pairs

An `Order` has multiple tags; to index by **each tag**, transform:

```text
Order O-100: [java, digital]
       |
       +--> ("java", "O-100")
       +--> ("digital", "O-100")
```

Then group:

```java
Map<String, List<String>> idsByTag =
    orders.stream()
        .flatMap(order ->
            order.tags().stream()
                .map(tag -> Map.entry(
                    tag, order.id()
                ))
        )
        .collect(Collectors.groupingBy(
            Map.Entry::getKey,
            Collectors.mapping(
                Map.Entry::getValue,
                Collectors.toList()
            )
        ));
```

`Map.entry` forbids null keys and values, matching an `Order` model that validates them upfront.

### Same Idea with Downstream `flatMapping`

You can keep grouping by an order key while each `Order` contributes multiple values to its bucket:

```java
Map<String, Set<String>> tagsByCustomer =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            Collectors.flatMapping(
                order -> order.tags().stream(),
                Collectors.toSet()
            )
        ));
```

This models **customer → tag set**, distinct from **tag → order list**. Check the direction of the relation carefully before choosing which `flatMap` form to write.

## 17. Key Equality: `equals` and `hashCode` Govern Grouping

Two keys land in the same group according to the Map's equality semantics.

Example:

```java
record RegionStatus(String region, Status status) {}
```

Two records with identical `region` and `status` compare equal via `equals` and share the same hash code, landing in the same bucket of a hash Map.

### A Mutable Key Can Corrupt an Index

```java
final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof MutableKey other
            && java.util.Objects.equals(
                code, other.code
            );
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}
```

If `MutableKey("A")` is placed in a `HashMap` and `code` changes to `"B"`, its hash code shifts and subsequent lookups fail to find the old bucket. Therefore **Map keys must remain immutable throughout their lifetime as keys**.

### Key Canonicalization Is Domain Policy

`" C-A "` and `"C-A"` denote the same customer only if the domain contract trims whitespace; display names may require specific Unicode/locale rules.

Canonicalize at the ingestion boundary or in a value object constructor, never by mutating keys after Map insertion. Avoid default-locale `toLowerCase()` for technical codes when cross-environment determinism is needed; use `Locale.ROOT` when the policy calls for case folding.

## 18. Missing Data and `null` Must Be Modeled Explicitly

Null-sensitive APIs:

- `Collectors.groupingBy` rejects `null` keys from the classifier.
- `Collectors.toUnmodifiableMap` rejects `null` keys and values.
- `Map.entry(k,v)` rejects `null`.
- `List.copyOf` and `Set.copyOf` reject `null` elements.
- `Map.get(key) == null` cannot distinguish a **missing key** from a **key mapped to null** in Maps permitting null values.

### Three Options When `customerId` Is Missing

1. **Reject the `Order`:** customer ID is mandatory in the domain.
2. **Use a clearly named sentinel key:** e.g., enum `CustomerGroup.UNKNOWN`, if it is a genuine business bucket.
3. **Filter out invalid records:** only when skipping is permitted; count/log skipped rows for auditing.

Never turn every `null` blindly into `"UNKNOWN"`; that conflates distinct data-quality failures into one opaque bucket.

### Missing Key vs. Empty Bucket

- `map.containsKey(k)` is false: key absent.
- `map.containsKey(k)` is true with `map.get(k).isEmpty()`: key present with empty bucket.

This distinction is vital with downstream `filtering` and partitioning.

## 19. Shallow Immutability: Outer Map and Inner Buckets Are Two Layers

Default grouping results are typically mutable:

```java
Map<String, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

If you only wrap the outer layer:

```java
Map<String, List<Order>> outer =
    Map.copyOf(grouped);
```

callers cannot invoke `outer.put(...)`, yet they can still mutate `outer.get("C-A").add(...)` if the inner List remains mutable.

### Freezing Both Layers

```java
Map<String, List<Order>> frozenBuckets =
    grouped.entrySet().stream()
        .collect(Collectors.toUnmodifiableMap(
            Map.Entry::getKey,
            e -> List.copyOf(e.getValue())
        ));
```

This freezes both the Map and every bucket List, though it does not guarantee Map iteration order.

### Preserving Group Iteration Order

Build a local `LinkedHashMap` and wrap it:

```java
Map<String, List<Order>> copy =
    new LinkedHashMap<>();

grouped.forEach((key, bucket) ->
    copy.put(key, List.copyOf(bucket))
);

Map<String, List<Order>> snapshot =
    Collections.unmodifiableMap(copy);
```

To preserve **first-seen key order**, `grouped` itself must also be ordered (e.g., created with `LinkedHashMap::new`). `Collections.unmodifiableMap` returns an unmodifiable **view**, which is safe at the boundary as long as `copy` stays strictly local and **never leaks or gets mutated elsewhere**.

### What About the Elements?

If `Order` is a mutable JavaBean, `List.copyOf` does not clone each `Order`. Achieving deep immutability requires value-object element types or defensive snapshots of nested fields.

## 20. Input Snapshots and Consistency

A grouping function looks pure:

```java
Map<String, List<Order>> groupOrders(
        List<Order> orders) {
    return orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
}
```

Yet if `orders` is a mutable List modified concurrently by another thread, traversal can observe mixed states, throw `ConcurrentModificationException`, or produce an inconsistent snapshot. This is **not a transaction mechanism**.

### Separating Shell and Pure Core

```text
[R] read Orders at a consistent boundary
           |
           v
[V] List<OrderValue> snapshot
           |
           v
[P] grouping / partitioning / indexing
           |
           v
[V] immutable summary / index
           |
           v
[W] persist or emit report (if needed)
```

`List.copyOf(source)` copies only **List structure** at read time; if the source is concurrently mutated without coordination, it does not guarantee an atomic snapshot. Proper locking, transactions, or atomic snapshot APIs may be needed.

## 21. Encounter Order and Iteration Order Are Two Different Things

**Encounter order** is the element traversal order of an ordered source/pipeline, such as a sequential `List.stream()`.

**Map iteration order** is the order in which entries are visited after grouping.

Keep these separate:

- `ArrayList` yields an ordered stream matching element indices.
- Default `groupingBy` makes no promise on key order.
- Buckets built via `toList()` on a sequential ordered stream retain insertion encounter order.
- `HashMap` must never be relied upon for report ordering.
- `LinkedHashMap` preserves **first-seen key order** when supplied as the map factory.
- `TreeMap` orders keys by comparator, with different complexity from hash maps.

### Choosing `LinkedHashMap`

```java
Map<String, List<Order>> groups =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            LinkedHashMap::new,
            Collectors.toList()
        ));
```

### Choosing `TreeMap`

```java
Map<String, List<Order>> groups =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            TreeMap::new,
            Collectors.toList()
        ));
```

`TreeMap` requires keys to have natural ordering or an explicit comparator. If using a composite key without `Comparable`, supply a comparator explicitly.

## 22. Within-Bucket Element Order Must Be Stated Explicitly

When multiple `Order`s share a customer, two distinct requirements exist:

1. Preserve input **encounter order**.
2. Sort by **timestamp** or **id**.

State the contract explicitly and sort buckets if needed:

```java
List<Order> sorted =
    grouped.getOrDefault("C-A", List.of())
        .stream()
        .sorted(Comparator.comparing(Order::id))
        .toList();
```

`Stream.toList()` (Java 16+) returns an unmodifiable List. Do not assume `Collectors.toList()` or every parallel collector shares identical mutability or ordering contracts.

Related point: **key ordering** and **per-bucket element ordering** are independent controls. Sorting the outer Map does not sort inner Lists.

## 23. `groupingByConcurrent` and Ordering Trade-Offs

Java supports:

```java
ConcurrentMap<String, List<Order>> grouped =
    orders.parallelStream()
        .collect(Collectors.groupingByConcurrent(
            Order::customerId
        ));
```

A concurrent collector can improve throughput on suitable workloads, yet it does not guarantee **encounter order inside each bucket** like a sequential ordered grouping.

### Do Not Assume Everything Is Thread-Safe Because the Outer Map Is Concurrent

During collection, the collector manages accumulation safely per its contract. Once returned, **threads must not freely mutate value Lists** just because the outer type is `ConcurrentMap`.

Likewise, using a concurrent collector **does not make stateful classifiers or downstream callbacks safe**.

### When Is It Worth Trying?

- Many independent elements, pure classifier, and non-trivial per-element work.
- Well-distributed key cardinality without severe contention on a few hot keys.
- In-bucket encounter order is unneeded, or buckets are explicitly sorted afterward.
- Profiling confirms net gains after accounting for splitting, synchronization, and GC overhead.

## 24. `parallelStream` Does Not Automatically Speed Up Grouping

Standard `groupingBy` in parallel can require **merging intermediate Maps**, which is expensive when key counts are high.

More CPU cores do not guarantee linear speedups because:

- Small inputs get swamped by splitting/merging overhead.
- Skewed keys cause heavy contention on a single bucket.
- Slow I/O or shared locks inside classifiers bottleneck workers.
- Accumulators allocate many temporary Lists and Maps.
- Cache misses, GC, and memory bandwidth dominate.
- Strict ordering requirements force re-sorting or sequential merging.

In consistency-critical tasks, **correctness first, measure second**. Profile with JMH or realistic benchmarks when performance matters; never change semantics solely to enable `.parallel()`.

## 25. Associativity, Identity, and Summation

For a reduction that splits work, the combiner should have an identity element and be associative over the valid domain.

Mathematical integer addition satisfies:

\[
(a+b)+c=a+(b+c),\qquad a+0=a.
\]

However, Java `long` is finite:

- `+` overflows silently.
- `Math.addExact` throws immediately on intermediate overflow.
- **Non-negative** amounts ensure exceeding the sum limit triggers consistently regardless of grouping order.
- With mixed positive/negative amounts, one grouping order might overflow mid-calculation while another stays in range; consider that contract when comparing exception behavior.
- `double` is not strictly associative bit-for-bit due to rounding.

### When Exact Precision Beyond `long` Is Required

Use `BigInteger` or `BigDecimal` with explicit scale/rounding rules. In this lab, non-negative `long amountCents` with `Math.addExact` ensures money never silently wraps.

## 26. Cardinality, Memory, and Time

For \(n\) elements and \(k\) distinct keys:

| Operation | Typical Time | Result Memory |
| --- | --- | --- |
| Hash-based grouping | ~\(O(n)\) expected | \(O(n+k)\) references/entries |
| Partitioning | \(O(n)\) | \(O(n)\) across two buckets |
| Hash-based indexing | ~\(O(n)\) expected | \(O(k)\), with unique keys \(k=n\) |
| Hash-based Map lookup | Near \(O(1)\) average | No extra index allocation |
| `TreeMap` grouping | \(O(n\log k)\) typical | \(O(n+k)\) |
| Sorting each bucket | Proportional to \(\sum_i n_i\log n_i\) | Depends on sort algorithm |

These are algorithmic estimates, not JVM benchmark guarantees.

### Excessive Cardinality

Grouping by a unique `requestId` over millions of requests allocates nearly a million buckets—rarely useful aggregation if you only wanted summary metrics. Pick keys at the right granularity (day, status, region) to avoid bloating heap memory needlessly.

### Stream Grouping Is a Terminal Operation

`collect(groupingBy(...))` must consume the entire finite source to materialize the full map. It is **not a lazy Map** computing buckets on demand. Although intermediate `map`/`filter` steps are lazy, `collect` is terminal and materializes the result structure.

On infinite sources, full grouping never terminates. For massive or unbounded event streams, consider **windowing, incremental aggregation, streaming databases, bounded state**, and retention policies.

## 27. Single-Use Streams and Reuse Pitfalls

In Java, a `Stream` **cannot run multiple terminal operations**:

```java
Stream<Order> stream = orders.stream();

Map<String, List<Order>> groups =
    stream.collect(Collectors.groupingBy(
        Order::customerId
    ));

// Invalid: stream has already been consumed.
// long count = stream.count();
```

To run multiple independent computations, open fresh streams from a **replayable source**:

```java
long count = orders.stream().count();

Map<String, List<Order>> groups =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId
        ));
```

If the source is genuinely single-pass, use a collector that computes multiple metrics in one pass, or redesign the pipeline. `Collectors.teeing` (Java 12+) combines two downstream collectors in one pass, though it does not solve memory/I/O limits for unbounded streams.

## 28. `collectingAndThen` Freezes Buckets Immediately During Collection

```java
Map<String, List<Order>> grouped =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::customerId,
            LinkedHashMap::new,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        ));
```

Bucket Lists are now unmodifiable, **yet the outer `LinkedHashMap` remains mutable**.

When the Map is strictly local with no external aliases:

```java
Map<String, List<Order>> result =
    Collections.unmodifiableMap(grouped);
```

callers cannot mutate either the buckets or the outer Map via the API, and `LinkedHashMap` key ordering stays intact—provided `grouped` never escapes before wrapping and `Order` elements are immutable by contract.

### Alternative

```java
Map<String, List<Order>> result = Map.copyOf(grouped);
```

`Map.copyOf` makes no iteration-order guarantee. Choose according to whether you only need **unmodifiability** or also **ordered key iteration**.

## 29. Partitioning and Immutable Snapshots

```java
Map<Boolean, List<Order>> partitions =
    orders.stream()
        .collect(Collectors.partitioningBy(
            Order::priority,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        ));

Map<Boolean, List<Order>> immutable =
    Map.copyOf(partitions);
```

This creates both keys with frozen bucket Lists, then freezes the outer Map.

**Note:** `Map.copyOf` does not guarantee entry iteration order, though with only two Boolean keys iteration order should not be part of the contract anyway; query directly via `get(true)` and `get(false)`.

### Must the Original Source Be Copied?

If `orders` is a `List<Order>` built from immutable `Order` value objects, grouped, partitioned, and indexed structures can safely share `Order` references without cloning. Structural sharing reduces copying, provided **`Order` and its nested fields are immutable**.

## 30. Preparing the Lab: Dataset and Invariants

The Java 17 program below operates on six order records.

| ID | Customer | Region | Status | Amount (cents) | Priority | Tags |
| --- | --- | --- | --- | ---: | --- | --- |
| O-100 | C-A | VN | PAID | 12,000 | Yes | java, digital |
| O-101 | C-B | VN | PENDING | 8,000 | No | paper |
| O-102 | C-A | SG | PAID | 25,000 | No | java, export |
| O-103 | C-C | VN | CANCELLED | 5,000 | No | paper, gift |
| O-104 | C-B | SG | PAID | 16,000 | Yes | digital, gift |
| O-105 | C-A | VN | PENDING | 9,000 | Yes | java |

All initial records start at `revision=1`.

### Domain Invariants

- `id`, `customerId`, and `region` are non-null, non-blank, and stripped in constructors.
- `status` is non-null and a valid enum constant.
- `amountCents` is non-negative; never mix currencies when summing.
- `revision >= 0` and increments when an order is updated.
- `tags` is an immutable `Set` snapshot of `String`s without nulls or blanks.
- Initial IDs are unique. **Update streams** may repeat an ID to represent newer revisions.
- No DB, clock, or global state accesses occur inside grouping/indexing operations.
- All outputs returned from the lab's public API are frozen per contract.

### Expected Results

- `byCustomer.get("C-A")` has three orders: O-100, O-102, O-105.
- `priority.get(true)` contains O-100, O-104, O-105.
- Customer C-A total across all statuses is 46,000 cents.
- Order counts for PAID/PENDING/CANCELLED are 3/2/1.
- **Paid** totals are 41,000 cents in SG and 12,000 cents in VN.
- `idsByTag.get("java")` is `[O-100, O-102, O-105]`.
- Customer C-C remains present in the downstream-filtered PAID map with an empty bucket.
- The latest index selects revision 2 of O-101 when an update event arrives.

## 31. Classifying Outputs by Contract

In this lab, we intentionally define:

| Method | Relation Multiplicity | Result Structure |
| --- | --- | --- |
| `byCustomer` | 1 customer → many orders | `Map<String,List<Order>>` |
| `partitionPriority` | True/false → many orders | `Map<Boolean,List<Order>>` |
| `indexUnique` | 1 ID → 1 Order | `Map<String,Order>` |
| `latestById` | 1 ID → highest-revision record | `Map<String,Order>` |
| `countByStatus` | 1 status → 1 count | `Map<Status,Long>` |
| `paidTotalByRegion` | 1 region → 1 total | `Map<String,Long>` |
| `countByRegionStatus` | 1 composite key → count | `Map<RegionStatus,Long>` |
| `paidIdsKeepCustomers` | 1 customer → 0..n paid IDs | `Map<String,List<String>>` |
| `idsByTag` | 1 tag → many IDs | `Map<String,List<String>>` |
| `totalByCustomer` | 1 customer → 1 total | `Map<String,Long>` |

Naming methods in domain language makes intent much clearer than letting callers write ad-hoc collectors lacking consistent null, duplicate, or immutability policies.

## 32. Complete Program: `GroupingPartitionIndexLab.java`

Create `GroupingPartitionIndexLab.java` in a Java 17+ project with the following code.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class GroupingPartitionIndexLab {

    enum Status {
        PAID, PENDING, CANCELLED
    }

    record Order(
            String id,
            String customerId,
            String region,
            Status status,
            long amountCents,
            boolean priority,
            long revision,
            Set<String> tags) {

        Order {
            id = requiredText(id, "id");
            customerId = requiredText(
                customerId, "customerId"
            );
            region = requiredText(region, "region");

            Objects.requireNonNull(status, "status");

            if (amountCents < 0L || revision < 0L) {
                throw new IllegalArgumentException(
                    "Negative amount or revision"
                );
            }

            tags = Set.copyOf(
                Objects.requireNonNull(tags, "tags")
            );

            for (String tag : tags) {
                if (tag.isBlank()) {
                    throw new IllegalArgumentException(
                        "Blank tag"
                    );
                }
            }
        }

        Order withRevision(
                Status nextStatus,
                long nextAmountCents,
                long nextRevision) {

            return new Order(
                id,
                customerId,
                region,
                nextStatus,
                nextAmountCents,
                priority,
                nextRevision,
                tags
            );
        }
    }

    record RegionStatus(
            String region,
            Status status) {

        RegionStatus {
            region = requiredText(region, "region");
            Objects.requireNonNull(status, "status");
        }
    }

    static String requiredText(
            String value,
            String field) {

        String normalized =
            Objects.requireNonNull(value, field)
                .strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "Blank " + field
            );
        }

        return normalized;
    }

    // ===== Unmutated sample data =====

    static List<Order> sampleOrders() {
        return List.of(
            new Order(
                "O-100", "C-A", "VN",
                Status.PAID, 12_000L,
                true, 1L,
                Set.of("java", "digital")
            ),
            new Order(
                "O-101", "C-B", "VN",
                Status.PENDING, 8_000L,
                false, 1L,
                Set.of("paper")
            ),
            new Order(
                "O-102", "C-A", "SG",
                Status.PAID, 25_000L,
                false, 1L,
                Set.of("java", "export")
            ),
            new Order(
                "O-103", "C-C", "VN",
                Status.CANCELLED, 5_000L,
                false, 1L,
                Set.of("paper", "gift")
            ),
            new Order(
                "O-104", "C-B", "SG",
                Status.PAID, 16_000L,
                true, 1L,
                Set.of("digital", "gift")
            ),
            new Order(
                "O-105", "C-A", "VN",
                Status.PENDING, 9_000L,
                true, 1L,
                Set.of("java")
            )
        );
    }

    // ===== 1:N grouping by customer =====

    static Map<String, List<Order>> byCustomer(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, List<Order>> buckets =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::customerId,
                    LinkedHashMap::new,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        List::copyOf
                    )
                ));

        // buckets is a strictly local, non-leaked variable.
        return Collections.unmodifiableMap(buckets);
    }

    // ===== Partitioning by priority =====

    static Map<Boolean, List<Order>> partitionPriority(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<Boolean, List<Order>> buckets =
            orders.stream()
                .collect(Collectors.partitioningBy(
                    Order::priority,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        List::copyOf
                    )
                ));

        return Map.copyOf(buckets);
    }

    // ===== 1:1 index. Duplicate ID is an error =====

    static Map<String, Order> indexUnique(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        return orders.stream()
            .collect(Collectors.toUnmodifiableMap(
                Order::id,
                Function.identity()
            ));
    }

    // ===== Revision merge with conflict check on ties =====

    static Order chooseLatest(Order left, Order right) {
        if (!left.id().equals(right.id())) {
            throw new IllegalArgumentException(
                "Cannot merge distinct IDs"
            );
        }

        if (left.revision() == right.revision()) {
            if (!left.equals(right)) {
                throw new IllegalStateException(
                    "Conflicting same revision: "
                    + left.id()
                );
            }
            return left;
        }

        return left.revision() > right.revision()
            ? left
            : right;
    }

    static Map<String, Order> latestById(
            List<Order> events) {

        Objects.requireNonNull(events, "events");

        return events.stream()
            .collect(Collectors.toUnmodifiableMap(
                Order::id,
                Function.identity(),
                GroupingPartitionIndexLab::chooseLatest
            ));
    }

    // ===== Count by status, populating all enum keys =====

    static Map<Status, Long> countByStatus(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<Status, Long> sparse =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::status,
                    () -> new EnumMap<>(Status.class),
                    Collectors.counting()
                ));

        EnumMap<Status, Long> complete =
            new EnumMap<>(Status.class);

        for (Status status : Status.values()) {
            complete.put(
                status,
                sparse.getOrDefault(status, 0L)
            );
        }

        return Collections.unmodifiableMap(complete);
    }

    // ===== Sum PAID orders by region =====

    static Map<String, Long> paidTotalByRegion(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, Long> totals =
            orders.stream()
                .filter(o -> o.status() == Status.PAID)
                .collect(Collectors.groupingBy(
                    Order::region,
                    TreeMap::new,
                    Collectors.reducing(
                        0L,
                        Order::amountCents,
                        Math::addExact
                    )
                ));

        return Collections.unmodifiableMap(totals);
    }

    // ===== Group by composite record key =====

    static Map<RegionStatus, Long> countByRegionStatus(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<RegionStatus, Long> counts =
            orders.stream()
                .collect(Collectors.groupingBy(
                    o -> new RegionStatus(
                        o.region(), o.status()
                    ),
                    Collectors.counting()
                ));

        return Map.copyOf(counts);
    }

    // ===== Downstream filtering keeps every customer key =====

    static Map<String, List<String>>
            paidIdsKeepCustomers(List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, List<String>> buckets =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::customerId,
                    LinkedHashMap::new,
                    Collectors.filtering(
                        o -> o.status() == Status.PAID,
                        Collectors.mapping(
                            Order::id,
                            Collectors.collectingAndThen(
                                Collectors.toList(),
                                List::copyOf
                            )
                        )
                    )
                ));

        return Collections.unmodifiableMap(buckets);
    }

    // ===== Multimap by individual tag =====

    static Map<String, List<String>> idsByTag(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, List<String>> buckets =
            orders.stream()
                .flatMap(order ->
                    order.tags().stream()
                        .map(tag -> Map.entry(
                            tag, order.id()
                        ))
                )
                .collect(Collectors.groupingBy(
                    Map.Entry::getKey,
                    TreeMap::new,
                    Collectors.mapping(
                        Map.Entry::getValue,
                        Collectors.collectingAndThen(
                            Collectors.toList(),
                            List::copyOf
                        )
                    )
                ));

        return Collections.unmodifiableMap(buckets);
    }

    // ===== Total across all statuses by customer =====

    static Map<String, Long> totalByCustomer(
            List<Order> orders) {

        Objects.requireNonNull(orders, "orders");

        Map<String, Long> totals =
            orders.stream()
                .collect(Collectors.groupingBy(
                    Order::customerId,
                    TreeMap::new,
                    Collectors.reducing(
                        0L,
                        Order::amountCents,
                        Math::addExact
                    )
                ));

        return Collections.unmodifiableMap(totals);
    }

    static List<Order> sampleEventsWithUpdate() {
        List<Order> originals = sampleOrders();

        Order updated = originals.get(1)
            .withRevision(
                Status.PAID,
                9_500L,
                2L
            );

        ArrayList<Order> events =
            new ArrayList<>(originals);

        events.add(updated);

        return List.copyOf(events);
    }

    // ===== Driver =====

    public static void main(String[] args) {
        List<Order> orders = sampleOrders();

        Map<String, List<Order>> customers =
            byCustomer(orders);

        System.out.println(customers.keySet());
        // [C-A, C-B, C-C]

        System.out.println(
            customers.get("C-A").stream()
                .map(Order::id)
                .toList()
        );
        // [O-100, O-102, O-105]

        Map<Boolean, List<Order>> priorities =
            partitionPriority(orders);

        System.out.println(
            priorities.get(true).stream()
                .map(Order::id)
                .toList()
        );
        // [O-100, O-104, O-105]

        System.out.println(
            indexUnique(orders).get("O-102")
                .amountCents()
        );
        // 25000

        System.out.println(
            countByStatus(orders).get(Status.PAID)
        );
        // 3

        System.out.println(
            countByStatus(orders).get(Status.PENDING)
        );
        // 2

        System.out.println(
            paidTotalByRegion(orders).get("SG")
        );
        // 41000

        System.out.println(
            paidTotalByRegion(orders).get("VN")
        );
        // 12000

        System.out.println(
            countByRegionStatus(orders).get(
                new RegionStatus(
                    "VN", Status.PENDING
                )
            )
        );
        // 2

        System.out.println(
            paidIdsKeepCustomers(orders).get("C-C")
        );
        // []

        System.out.println(idsByTag(orders).get("java"));
        // [O-100, O-102, O-105]

        System.out.println(
            totalByCustomer(orders).get("C-A")
        );
        // 46000

        Order latest =
            latestById(sampleEventsWithUpdate())
                .get("O-101");

        System.out.println(latest.revision());
        // 2

        System.out.println(latest.amountCents());
        // 9500

        // Source remains unchanged; old Order not mutated.
        System.out.println(orders.get(1).amountCents());
        // 8000
    }
}
```

### Key Takeaways Illustrated by the Program

- `byCustomer` builds buckets in first-seen key order of the ordered sequential stream using `LinkedHashMap`, returning both outer Map and inner Lists unmodifiable.
- `partitionPriority` always emits both boolean sides with frozen Lists.
- `indexUnique` rejects duplicate IDs instead of assuming first-wins or last-wins.
- `latestById` resolves by revision and catches conflicts **when two same-revision records are directly merged** with differing payloads.
- `countByStatus` populates zero entries for absent statuses using `EnumMap`.
- `paidTotalByRegion` filters to `PAID` first, uses `Math.addExact` to catch overflow, and uses `TreeMap` for sorted region keys.
- `countByRegionStatus` uses a composite record key rather than string concatenation.
- `paidIdsKeepCustomers` preserves an empty bucket for a customer with only CANCELLED orders.
- `idsByTag` demonstrates many-to-many indexing via `(tag, id)` pairs rather than grouping by the tag `Set` object.
- `totalByCustomer` sums across all statuses because that matches its name; for **net revenue**, filter to PAID or follow an explicit accounting rule.

## 33. Limitation of Checking Conflicts Inside a Single-Pass `latest` Collect

`chooseLatest` detects conflicts when **two records sharing ID and revision** meet in a merge call. Yet single-pass `toUnmodifiableMap` only keeps the highest-revision candidate seen along the reduction path.

Consider a history containing:

```text
O-1 rev=1 payload=A
O-1 rev=1 payload=B (conflict)
O-1 rev=2 payload=C
```

Depending on merge evaluation order, `rev=2` can overtake early, causing the two `rev=1` records **never to be compared against each other**. Therefore **never advertise `latestById` as a validator of every historical conflict**.

To audit every revision in event sourcing:

1. Group/validate by **composite key `(id, revision)`** first.
2. Flag conflicts whenever the same `(id, revision)` pair carries differing payloads.
3. Only after obtaining a consistent version set, pick the highest revision per ID.
4. Ensure revisions/sequences carry well-defined cross-source semantics.

There is an essential difference between **selecting current state** and **auditing full-history consistency**.

## 34. Hand-Checking the Calculations

### Status Counts

| Status | Orders | Count |
| --- | --- | ---: |
| PAID | O-100, O-102, O-104 | 3 |
| PENDING | O-101, O-105 | 2 |
| CANCELLED | O-103 | 1 |

Total occurrences equal \(3+2+1=6\).

### Customer Totals

| Customer | Addition | Total cents |
| --- | --- | ---: |
| C-A | 12,000 + 25,000 + 9,000 | 46,000 |
| C-B | 8,000 + 16,000 | 24,000 |
| C-C | 5,000 | 5,000 |

Sum across all statuses: \(46\,000+24\,000+5\,000=75\,000\). That is not necessarily "revenue" since PENDING and CANCELLED are included.

### Paid Totals by Region

| Region | Paid Orders | Total cents |
| --- | --- | ---: |
| VN | O-100 | 12,000 |
| SG | O-102, O-104 | 41,000 |

Total PAID equals \(53\,000\) cents.

### VN + PENDING Count

`RegionStatus("VN",PENDING)` matches O-101 and O-105, so count is **2**.

### Tag Index

- `java`: O-100, O-102, O-105.
- `digital`: O-100, O-104.
- `paper`: O-101, O-103.
- `gift`: O-103, O-104.
- `export`: O-102.

Total `(tag, order)` pairs equal **10**, exceeding the order count (6) because one order carries multiple tags. This reflects a many-to-many relation, **not an Order duplication bug**.

## 35. JUnit 5 Test Suite

JUnit 5 is an external testing library outside Java SE. `GroupingPartitionIndexLabTest.java` below assumes the **same package** as the lab class so it can access package-private nested types and methods.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class GroupingPartitionIndexLabTest {

    private final List<GroupingPartitionIndexLab.Order>
        orders = GroupingPartitionIndexLab.sampleOrders();

    @Test
    void groupingKeepsAllCustomerOccurrences() {
        var groups =
            GroupingPartitionIndexLab.byCustomer(orders);

        assertEquals(
            List.of("C-A", "C-B", "C-C"),
            List.copyOf(groups.keySet())
        );

        assertEquals(
            List.of("O-100", "O-102", "O-105"),
            groups.get("C-A").stream()
                .map(GroupingPartitionIndexLab.Order::id)
                .toList()
        );

        long totalOccurrences =
            groups.values().stream()
                .mapToLong(List::size)
                .sum();

        assertEquals(orders.size(), totalOccurrences);
    }

    @Test
    void bothOuterMapAndBucketAreUnmodifiable() {
        var groups =
            GroupingPartitionIndexLab.byCustomer(orders);

        assertThrows(
            UnsupportedOperationException.class,
            () -> groups.put("C-X", List.of())
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> groups.get("C-A").clear()
        );
    }

    @Test
    void partitionHasBothSidesAndNoMissingOrders() {
        var partitions =
            GroupingPartitionIndexLab
                .partitionPriority(orders);

        assertEquals(
            Set.of(true, false),
            partitions.keySet()
        );

        assertEquals(3, partitions.get(true).size());
        assertEquals(3, partitions.get(false).size());

        assertEquals(
            List.of("O-100", "O-104", "O-105"),
            partitions.get(true).stream()
                .map(GroupingPartitionIndexLab.Order::id)
                .toList()
        );

        assertEquals(
            orders.size(),
            partitions.get(true).size()
                + partitions.get(false).size()
        );
    }

    @Test
    void emptyPartitionStillContainsTwoKeys() {
        var empty =
            GroupingPartitionIndexLab.partitionPriority(
                List.of()
            );

        assertEquals(
            Set.of(true, false),
            empty.keySet()
        );

        assertEquals(List.of(), empty.get(true));
        assertEquals(List.of(), empty.get(false));
    }

    @Test
    void uniqueIndexHasOneEntryPerOrder() {
        var index =
            GroupingPartitionIndexLab.indexUnique(orders);

        assertEquals(orders.size(), index.size());
        assertEquals(
            25_000L,
            index.get("O-102").amountCents()
        );
    }

    @Test
    void duplicateIdIsRejectedByUniqueIndex() {
        var existing = orders.get(0);

        assertThrows(
            IllegalStateException.class,
            () -> GroupingPartitionIndexLab.indexUnique(
                List.of(existing, existing)
            )
        );
    }

    @Test
    void latestVersionWinsWithoutChangingOldOrder() {
        var events =
            GroupingPartitionIndexLab
                .sampleEventsWithUpdate();

        var latest =
            GroupingPartitionIndexLab.latestById(events);

        var updated = latest.get("O-101");

        assertEquals(2L, updated.revision());
        assertEquals(9_500L, updated.amountCents());
        assertEquals(
            GroupingPartitionIndexLab.Status.PAID,
            updated.status()
        );

        assertEquals(8_000L, orders.get(1).amountCents());
        assertEquals(
            GroupingPartitionIndexLab.Status.PENDING,
            orders.get(1).status()
        );
    }

    @Test
    void conflictingEqualRevisionIsRejectedWhenMerged() {
        var original = orders.get(1);

        var conflicting = original.withRevision(
            GroupingPartitionIndexLab.Status.PAID,
            9_500L,
            original.revision()
        );

        assertThrows(
            IllegalStateException.class,
            () -> GroupingPartitionIndexLab.latestById(
                List.of(original, conflicting)
            )
        );
    }

    @Test
    void statusCountsIncludeAbsentStatusesAsZero() {
        var counts =
            GroupingPartitionIndexLab.countByStatus(orders);

        assertEquals(
            3L,
            counts.get(GroupingPartitionIndexLab.Status.PAID)
                .longValue()
        );

        assertEquals(
            2L,
            counts.get(GroupingPartitionIndexLab.Status.PENDING)
                .longValue()
        );

        assertEquals(
            1L,
            counts.get(GroupingPartitionIndexLab.Status.CANCELLED)
                .longValue()
        );

        var empty =
            GroupingPartitionIndexLab.countByStatus(
                List.of()
            );

        for (var status :
                GroupingPartitionIndexLab.Status.values()) {
            assertEquals(0L, empty.get(status).longValue());
        }
    }

    @Test
    void totalsAreGroupedUnderCorrectKeys() {
        var customerTotals =
            GroupingPartitionIndexLab
                .totalByCustomer(orders);

        assertEquals(46_000L, customerTotals.get("C-A").longValue());
        assertEquals(24_000L, customerTotals.get("C-B").longValue());
        assertEquals(5_000L, customerTotals.get("C-C").longValue());

        var paidTotals =
            GroupingPartitionIndexLab
                .paidTotalByRegion(orders);

        assertEquals(12_000L, paidTotals.get("VN").longValue());
        assertEquals(41_000L, paidTotals.get("SG").longValue());
    }

    @Test
    void compositeKeyMatchesRegionAndStatus() {
        var counts =
            GroupingPartitionIndexLab
                .countByRegionStatus(orders);

        var vnPending =
            new GroupingPartitionIndexLab.RegionStatus(
                "VN",
                GroupingPartitionIndexLab.Status.PENDING
            );

        assertEquals(2L, counts.get(vnPending).longValue());
    }

    @Test
    void downstreamFilteringKeepsEmptyCustomerGroup() {
        var groups =
            GroupingPartitionIndexLab
                .paidIdsKeepCustomers(orders);

        assertTrue(groups.containsKey("C-C"));
        assertEquals(List.of(), groups.get("C-C"));

        assertEquals(
            List.of("O-100", "O-102"),
            groups.get("C-A")
        );
    }

    @Test
    void tagIndexIsOneToMany() {
        var index =
            GroupingPartitionIndexLab.idsByTag(orders);

        assertEquals(
            List.of("O-100", "O-102", "O-105"),
            index.get("java")
        );

        assertEquals(
            List.of("O-103", "O-104"),
            index.get("gift")
        );

        long tagPairs =
            index.values().stream()
                .mapToLong(List::size)
                .sum();

        assertEquals(10L, tagPairs);
    }

    @Test
    void mutableSourceTagsAreNotRetained() {
        Set<String> mutable = new HashSet<>();
        mutable.add("java");

        var order = new GroupingPartitionIndexLab.Order(
            "O-1", "C-A", "VN",
            GroupingPartitionIndexLab.Status.PAID,
            100L, false, 1L,
            mutable
        );

        mutable.add("later");

        assertEquals(Set.of("java"), order.tags());

        assertThrows(
            UnsupportedOperationException.class,
            () -> order.tags().add("new")
        );
    }

    @Test
    void invalidDomainValuesAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new GroupingPartitionIndexLab.Order(
                " ", "C-A", "VN",
                GroupingPartitionIndexLab.Status.PAID,
                100L, false, 1L,
                Set.of()
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new GroupingPartitionIndexLab.Order(
                "O-1", "C-A", "VN",
                GroupingPartitionIndexLab.Status.PAID,
                -1L, false, 1L,
                Set.of()
            )
        );
    }

    @Test
    void exactTotalRejectsOverflow() {
        var a = new GroupingPartitionIndexLab.Order(
            "O-1", "C-A", "VN",
            GroupingPartitionIndexLab.Status.PAID,
            Long.MAX_VALUE, false, 1L,
            Set.of()
        );

        var b = new GroupingPartitionIndexLab.Order(
            "O-2", "C-B", "VN",
            GroupingPartitionIndexLab.Status.PAID,
            1L, false, 1L,
            Set.of()
        );

        assertThrows(
            ArithmeticException.class,
            () -> GroupingPartitionIndexLab
                .paidTotalByRegion(List.of(a, b))
        );
    }

    @Test
    void outputsDoNotMutateTheirInput() {
        List<GroupingPartitionIndexLab.Order> source =
            List.copyOf(orders);

        GroupingPartitionIndexLab.byCustomer(source);
        GroupingPartitionIndexLab.partitionPriority(source);
        GroupingPartitionIndexLab.indexUnique(source);
        GroupingPartitionIndexLab.idsByTag(source);

        assertEquals(orders, source);
    }
}
```

### Key Testing Checkpoints

- Sum of grouping bucket sizes equals total input occurrences.
- Partitioning holds both keys and accounts for all elements.
- Unique index rejects duplicate IDs; latest index picks revisions per policy.
- Both bucket Lists and outer Maps are unmodifiable via API.
- Tag snapshots do not retain aliases to mutable source `Set`s.
- Downstream `filtering` inside `groupingBy` retains empty buckets for seen customers.
- Composite keys work identically when freshly instantiated with equal components.
- `Math.addExact` prevents silent monetary overflow.
- Input Orders/Lists remain unmutated across multiple reports.

**Note:** the JUnit snippets are illustrative examples for projects with JUnit 5 configured. No build or test execution was performed during drafting; comprehensive code verification belongs to a separate QA stage.

## 36. Properties Suitable for Property-Based Testing

Stronger invariants beyond point examples:

### Grouping Preserves Every Occurrence

For any finite source and valid classifier:

\[
\sum_{bucket\in grouped.values}|bucket|=|input|.
\]

If the input has equal records, each occurrence is still counted.

### Partitioning Is a Complete Disjoint Split

\[
|T|+|F|=|input|,\qquad T\cap F=\varnothing
\]

where disjointness is interpreted by **occurrence index**, not content equality if the input contains duplicates.

### Unique Indexing

If all IDs are distinct:

\[
|indexUnique(input)|=|input|.
\]

And for every `Order`, `index.get(order.id()).equals(order)`.

### Total Count Across Statuses

\[
\sum_{s\in Status}countByStatus(s)=|input|.
\]

### Tag Indexing

Since each `Order` holds a deduplicated tag set:

\[
\sum_{tag}|idsByTag[tag]|
=\sum_{order}|order.tags|.
\]

### Output Immutability

When results claim unmodifiability, `put`, `remove`, `clear`, and bucket edits must be rejected by the API. With an immutable value model, external aliases cannot alter constructed results.

### Composite Keys

`new RegionStatus("VN",PAID)` must resolve to the same bucket as the value-equal key created during grouping, independent of object identity.

### Tests Cannot Prove Everything

Property-based testing samples broadly and uncovers counterexamples; it **does not provide formal proof** across all possible inputs, especially if classifiers perform I/O, data races occur, or arithmetic overflows.

## 37. Summing and Counting Need Explicit Error Policies

For modest counts, `Collectors.counting()` typically suffices. Yet `Long` still has finite bounds. With massive datasets or long-lived accumulators, overflow policy still matters.

For money:

- Never sum differing currencies together.
- Never use `double` when exact minor-unit precision is required.
- If amounts can be negative due to refunds, define adjustment/compensation semantics explicitly, noting that regrouping can alter whether intermediate `Math.addExact` calls overflow.
- When totals exceed `long`, consciously pick `BigInteger` or an exact decimal model.
- Never run `Math.addExact` inside a callback carrying mandatory side effects, as throwing mid-way leaves earlier effects uncommitted/unrolled back.

### A `BigInteger` Alternative

```java
Map<String, java.math.BigInteger> precise =
    orders.stream()
        .collect(Collectors.groupingBy(
            Order::region,
            Collectors.reducing(
                java.math.BigInteger.ZERO,
                order -> java.math.BigInteger.valueOf(
                    order.amountCents()
                ),
                java.math.BigInteger::add
            )
        ));
```

This converts `long` inputs into `BigInteger` before adding. Weigh allocation overhead against domain needs; not every report needs `BigInteger`.

## 38. Handle Invalid Rows Explicitly Instead of Dropping Data

An identifier or null error is never an excuse to silently drop an `Order` and report "six orders processed."

Model a validation stage explicitly:

```text
RawOrders
   |
   v
validate / normalize
   |
   +-- InvalidRows (error details)
   |
   v
List<ValidOrder>
   |
   +-- grouping
   +-- partitioning
   +-- indexing
   |
   v
Immutable reports
```

When APIs must return both errors and valid outputs, use a result type or structured report carrying `accepted`, `rejected`, and `reasons`. This aligns with **errors as values**, expressible cleanly via `sealed interface` in Java 17.

Crucially, **grouping by key is not source data validation**. Two records sharing a `customerId` are valid, while two sharing an `orderId` may be a violation. Integrity rules must be defined independently of collection reorganization tools.

## 39. When to Build an Index Upfront vs. Scan Directly?

An index incurs build time and heap memory; it pays off when lookups repeat across the same snapshot.

### One-Off Single-ID Lookup

```java
Order found = orders.stream()
    .filter(o -> o.id().equals("O-102"))
    .findFirst()
    .orElseThrow();
```

On a small `List`, this is simple and fast enough.

### Repeated Multi-ID Lookups

```java
Map<String, Order> index =
    GroupingPartitionIndexLab.indexUnique(orders);

Order a = index.get("O-100");
Order b = index.get("O-102");
```

Indexing once and querying repeatedly typically fits better. However, if the source keeps changing:

- Old-snapshot indexes **do not auto-update**.
- You need refresh, copy-on-write, versioned indexes, or a live store.
- Never mutate a Map while publishing it across threads under an immutable contract.
- When lookups require DB transactional consistency, an in-memory index is only one piece of the consistency design.

### Massive Datasets

Do not load entire DB tables onto the JVM heap merely to run `groupingBy`. At millions or billions of rows, push aggregation into **SQL `GROUP BY`**, streaming/windowing, or incremental aggregation. Keep in mind that SQL handles `NULL`, collation, isolation, and overflow differently from Java collectors—never assume identical edge-case semantics automatically.

### When to Group Full Records vs. Downstream Summaries?

If multiple downstream reports share the same buckets, reusing the grouped snapshot saves passes. If you only need one aggregate metric, holding full `List<Order>` buckets wastes memory—use downstream `counting` or `reducing` to store minimal state.

## 40. Common Misconceptions and Mistakes

| Misconception / Anti-Pattern | Why It Is Wrong | Better Design |
| --- | --- | --- |
| "`groupingBy` builds a one-to-one index." | Each key holds a `List`. | Use `toMap` for unique keys. |
| "`toMap` overwrites older records automatically." | The two-mapper overload throws on duplicates. | Pick a merge policy or keep the error. |
| "Same customer means duplicate error." | One customer validly places multiple orders. | `groupingBy(customerId)`. |
| "Deduplicate with first-wins everywhere." | Silently drops data or masks conflicts. | Validate domain constraints upfront. |
| "`partitioningBy` and `groupingBy(boolean)` are always identical." | Presence of both boolean keys differs. | Choose according to contract. |
| "Upstream `filter` and downstream `filtering` are identical." | Key sets / empty buckets differ. | Choose the intended semantics. |
| "Grouping sorts keys by default." | No iteration order is guaranteed. | Use `TreeMap` or explicit sort. |
| "`LinkedHashMap` sorts alphabetically." | It keeps insertion order, not alphabetical order. | Use `TreeMap` / explicit sort. |
| "Sorting the Map sorts its buckets." | Outer keys and inner Lists are independent. | Sort both layers if required. |
| "`Map.copyOf` freezes inner Lists." | Only freezes the outer Map. | `List.copyOf` every bucket. |
| "Records are always deeply immutable." | Components can be mutable objects. | Immutable value objects / defensive copies. |
| "Mutable keys still look up properly." | Hash/equality shift breaks lookup. | Use immutable keys. |
| "`equals` doesn't need to match `hashCode`." | Breaks hash Maps/Sets. | Maintain compatible overrides. |
| "`String` IDs normalize locale automatically." | Case/whitespace may differ. | Explicit policy canonicalization. |
| "`null` forms its own `groupingBy` bucket." | Java `groupingBy` rejects null keys. | Validate or use domain sentinel. |
| "`Map.get(k)==null` always means missing key." | Some Maps permit null values. | Use `containsKey` when applicable. |
| "Grouping by a tag `Set` indexes per tag." | The whole `Set` becomes one key. | `flatMap` into `(tag, id)` pairs. |
| "`Set` instead of `List` doesn't change meaning." | `Set` discards duplicate occurrences. | Match cardinality to requirements. |
| "`summingLong` is always safe for money." | Can overflow silently. | `Math.addExact` or `BigInteger`. |
| "Equal `amountCents` means directly summable." | May differ in currency or pricing period. | Unify units / FX versions. |
| "Collectors always emit immutable outputs." | Many return mutable containers. | Freeze all layers explicitly. |
| "Any lambda classifier is automatically pure." | May perform I/O or touch mutable state. | Snapshot inputs and keep classifiers pure. |
| "Parallel is always faster." | Merge/contention/ordering overhead hurts. | Benchmark realistic workloads. |
| "`ConcurrentMap` makes bucket Lists thread-safe." | Inner buckets carry their own contracts. | Avoid concurrent ad-hoc mutations. |
| "A `Stream` can be collected twice." | Streams are single-use. | Open a new stream or use `teeing`. |
| "`collect` produces a lazy Map." | Terminal `collect` eagerly evaluates all finite data. | Use windowing for unbounded streams. |
| "Latest index validates all historical conflicts." | Higher revisions can hide older same-rev conflicts. | Validate all `(id, revision)` pairs upfront. |
| "Summing all statuses equals revenue." | CANCELLED/PENDING are usually not revenue. | Filter by explicit accounting rules. |
| "Grouping many keys never loses data." | Nulls, invalid rows, or OOM still disrupt results. | Enforce validation and bounds. |
| "Immutable reports mean the DB is still current." | Snapshots can go stale. | Use versioning/optimistic locking on writes. |

## 41. Review Checklist for Grouping, Partitioning, and Indexing

### Relation Modeling

- [ ] Is the key relationship one-to-one, one-to-many, or many-to-many?
- [ ] Is unique ID an invariant, or are multiple revisions valid?
- [ ] Are duplicates errors, valid occurrences, or merge candidates?
- [ ] When merging, are **ties** and conflicting payloads explicitly handled?
- [ ] Do composite keys have explicit types with stable `equals`/`hashCode`?
- [ ] Must empty groups remain present in the report?
- [ ] Should buckets hold `List`, `Set`, or a single aggregated metric?
- [ ] Do "revenue" or "total" definitions specify which statuses count?

### Values and Side Effects

- [ ] Is the source a stable snapshot safe from concurrent mutation?
- [ ] Are key fields validated and canonicalized per policy?
- [ ] Are classifiers, predicates, mappers, and merge functions pure over inputs?
- [ ] Are DB calls, clocks, randomness, or mandatory logging kept out of callbacks?
- [ ] Is the outer Map frozen when public API contracts require it?
- [ ] Are inner Lists/Sets also snapshotted?
- [ ] Are contained elements immutable by contract?
- [ ] Are null, blank, or duplicate tags properly handled?
- [ ] Are currency units and overflow policies explicit?
- [ ] Are errors surfaced instead of being silently filtered away?

### Performance and Operations

- [ ] Is lookup performed once or repeatedly?
- [ ] Must key order, bucket order, or both be controlled?
- [ ] How high can key cardinality grow?
- [ ] Do we need full `Order` buckets, or only counts/IDs/totals?
- [ ] Is the stream replayable or single-pass?
- [ ] Is the collector parallel-safe with an associative merge operation?
- [ ] Could hot keys cause severe contention in concurrent collection?
- [ ] Does the index need refresh, versioning, or invalidation?
- [ ] Should aggregation be pushed to the database or windowed instead of held on heap?
- [ ] Have empty, singleton, duplicate-key, overflow, and multi-tag cases been tested?

## 42. Practice Exercises

### Exercise 1 — Identifying Output Shape

Given a list of `Order`s, you need **customer → all their orders**. Pick the appropriate `Map` type and collector.

### Exercise 2 — Unique Indexing

For **order ID → `Order`**, which collector raises an error if two orders share the same ID?

### Exercise 3 — Empty Partition

What keys and buckets does `partitioningBy(priority)` return on an empty source?

### Exercise 4 — Grouping by Boolean

If every `Order` has `priority=true`, does `groupingBy(Order::priority)` necessarily include key `false`?

### Exercise 5 — Counting

In the lab dataset, what are the order counts for `PAID`, `PENDING`, and `CANCELLED`?

### Exercise 6 — Partitioning

Which IDs belong to the priority group in the lab? Why do both buckets sum to 6?

### Exercise 7 — Customer C-A

Which orders belong to C-A, and what is the total `amountCents` across all statuses?

### Exercise 8 — Regional Paid Totals

Why is the PAID total 41,000 cents in SG and 12,000 cents in VN?

### Exercise 9 — Composite Key

Which `record` groups by region and status? What is the count for `(VN, PENDING)`?

### Exercise 10 — Nested Grouping

Write the return type for a report mapping "region → status → list of orders."

### Exercise 11 — Upstream vs. Downstream Filtering

Customer C-C only has a CANCELLED order. Why does C-C disappear with upstream filtering yet retain an empty bucket with downstream `filtering`?

### Exercise 12 — Downstream Mapping

If buckets should contain order IDs instead of `Order` objects, which downstream collector applies?

### Exercise 13 — Tag Indexing

Why does `groupingBy(Order::tags)` fail to index by individual tag `String`?

### Exercise 14 — Tag `java`

In the lab dataset, which IDs match tag `java`? What is the total count of `(tag, order)` pairs across the dataset?

### Exercise 15 — `List` vs. `Set`

If the input has two distinct events carrying identical payloads, when is `List` more appropriate than `Set`?

### Exercise 16 — Unique Duplicates

What happens if `toUnmodifiableMap(Order::id, identity())` receives two `Order`s sharing an ID?

### Exercise 17 — Latest Revision

An event log has O-101 rev1 PENDING 8,000 and rev2 PAID 9,500. Which version does `latestById` return?

### Exercise 18 — Conflict on Revision Tie

How does `chooseLatest` handle two records sharing ID and revision with differing payloads when directly merged?

### Exercise 19 — History Auditing

Why might `latestById` miss conflicts among older revisions once a newer revision wins early?

### Exercise 20 — Mutable Keys

An object serves as a `HashMap` key, then a field participating in `hashCode` changes. What risk arises?

### Exercise 21 — `null` Keys

If a `groupingBy` classifier returns `null` for an order, does Java place it in a null bucket automatically? How should it be handled?

### Exercise 22 — Two-Layer Immutability

Why is `Map.copyOf(grouped)` alone insufficient to publish an immutable `Map<K,List<V>>`?

### Exercise 23 — Ordering

You need regions sorted alphabetically in a report. Choose `LinkedHashMap` or `TreeMap`, and explain why.

### Exercise 24 — Parallel Collector

Does `groupingByConcurrent` automatically preserve encounter order inside each bucket `List`?

### Exercise 25 — Integer Overflow

Two PAID orders in the same region have amounts `Long.MAX_VALUE` and `1` cent. What happens when using `Math.addExact` inside `reducing`?

### Exercise 26 — Streaming

Why is `collect(groupingBy(...))` unsuitable for directly summarizing an infinite stream?

### Exercise 27 — Pure Core

Design the boundary for loading orders from a DB, grouping by status, and writing reports without putting I/O inside classifiers.

### Exercise 28 — Choosing the Right Tool

A team only needs order counts per status without retaining every `Order` in buckets. Which downstream collector fits and why?

## 43. Exercise Solutions Guide

**Exercise 1.** Use `Map<String,List<Order>>` with `Collectors.groupingBy(Order::customerId)`. This models a one-to-many relation.

**Exercise 2.** Use the two-argument `Collectors.toMap(Order::id,Function.identity())` or `toUnmodifiableMap`. Duplicate IDs throw `IllegalStateException`.

**Exercise 3.** The Map holds both `true` and `false`, each mapped to an empty list. `partitioningBy` guarantees both keys exist.

**Exercise 4.** No. Standard `groupingBy` only inserts keys observed in the input, so `false` can be absent.

**Exercise 5.** PAID 3, PENDING 2, CANCELLED 1; sum is 6.

**Exercise 6.** O-100, O-104, O-105. Every occurrence either satisfies or fails the predicate and never lands in both buckets, so their sizes sum to 6.

**Exercise 7.** O-100, O-102, O-105. Sum is \(12\,000+25\,000+9\,000=46\,000\) cents. This covers all statuses, not necessarily revenue.

**Exercise 8.** SG has O-102 (25,000) and O-104 (16,000) PAID, totaling 41,000. VN has only O-100 PAID at 12,000.

**Exercise 9.** `record RegionStatus(String region,Status status){}`; pair `("VN",PENDING)` matches O-101 and O-105, giving count 2.

**Exercise 10.** `Map<String,Map<Status,List<Order>>>`, via `groupingBy(Order::region,groupingBy(Order::status))`.

**Exercise 11.** Upstream `filter` drops C-C before the classifier ever sees its key; downstream `filtering` initializes C-C's group first, leaving an empty bucket when no order passes.

**Exercise 12.** `Collectors.mapping(Order::id,Collectors.toList())` inside `groupingBy`, optionally wrapped with `collectingAndThen(toList(),List::copyOf)` for unmodifiable buckets.

**Exercise 13.** `Order::tags` returns a `Set` used as **one composite key**. To key by each `String` tag, `flatMap` to `(tag,id)` entries first, then group.

**Exercise 14.** O-100, O-102, O-105. Total pairs are \(2+1+2+2+2+1=10\), because each order can carry multiple tags.

**Exercise 15.** Whenever each event occurrence must remain counted despite equal payloads, `List` accurately reflects multiplicity. `Set` applies only when deduplication is a domain requirement.

**Exercise 16.** Throws `IllegalStateException`; it never silently picks first or last.

**Exercise 17.** Rev2, status PAID, amount 9,500. Meanwhile rev1 in the original `List` remains untouched at PENDING/8,000.

**Exercise 18.** When two same-revision records with differing payloads are merged directly, `chooseLatest` throws `IllegalStateException`.

**Exercise 19.** The collector can discard older revision candidates once a higher revision wins, so two conflicting older payloads may never meet. Validate all `(id,revision)` pairs prior to picking the latest.

**Exercise 20.** The original hash bucket may no longer match the new hash code. Lookups and removals can fail to find the entry even though it still resides in the Map; keep keys immutable.

**Exercise 21.** No. Java's `groupingBy` rejects null classifier results. Choose an explicit contract: reject invalid rows, map to a domain sentinel, or filter and audit intentionally.

**Exercise 22.** `Map.copyOf` only freezes the outer Map, leaving inner Lists mutable. Freeze every bucket too and ensure element values obey immutability contracts.

**Exercise 23.** Choose `TreeMap` if keys have alphabetical natural ordering or a comparator. `LinkedHashMap` preserves insertion order rather than sorting.

**Exercise 24.** No. Concurrent grouping makes no guarantee on within-bucket encounter order; if order matters, use an order-preserving strategy and sort explicitly.

**Exercise 25.** Throws `ArithmeticException` on `long` overflow instead of silently wrapping around.

**Exercise 26.** `collect` is a terminal operation building a complete result over a finite stream; infinite streams never finish. Use windowing or bounded incremental aggregation.

**Exercise 27.** The shell loads and validates orders into a consistent snapshot; the pure core receives an immutable `List<Order>` for grouping/counting; the shell writes reports and handles transactions/versioning—never call the DB per order inside a classifier.

**Exercise 28.** Use `groupingBy(Order::status,Collectors.counting())` to keep only per-key counts instead of referencing every `Order` in bucket Lists. Populate missing statuses with `0L` in an `EnumMap` if reports require every enum constant.

## 44. Summary

**Grouping, partitioning, and key-based indexing** each transform an input collection into an organized output structure, yet they express **distinct cardinality relationships**:

- **Grouping** maps one key to **many elements**, typically `Map<K,List<T>>`.
- **Partitioning** splits inputs by a predicate into **two Boolean buckets**, with Java guaranteeing both keys are present.
- **Indexing** maps each identifier to **one record**, requiring duplicate detection or an explicit merge policy.

In Java 17, `Collectors.groupingBy`, `partitioningBy`, `toMap`, `toUnmodifiableMap`, and downstream collectors like `mapping`, `filtering`, `flatMapping`, `counting`, `reducing`, and `collectingAndThen` express these shapes closely in domain terms. Composite record keys and multi-level grouping model multiple dimensions cleanly without brittle string concatenation.

To make results genuinely reliable, control **key equality/hashing, nulls and duplicates, Map and bucket ordering, merge associativity, arithmetic overflow, snapshots across both outer Maps and inner buckets, and element immutability**. Callbacks passed to collectors are higher-order functions, not automatically pure: DB calls, clocks, randomness, or shared mutable state inside classifiers undermine reproducibility and parallel safety.

**Pragmatic design approach:** read and validate inputs at I/O boundaries, transform via pure functions over value objects, publish immutable snapshots where appropriate, and keep transactions/auditing outside collectors. At very large scale, account for key cardinality and consider incremental or database-level aggregation instead of holding every bucket on heap.

**Decisive questions:** *"May a key point to multiple values? Is a duplicate key a valid occurrence, a conflict, or a newer version of the same entity? At which layers must ordering and immutability be preserved?"* Clear answers let you pick grouping, partitioning, or indexing **accurately, testably, and without silent data loss**.

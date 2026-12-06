# Controlling Boxing, Allocations, and Initial Sizing

A **DATA_PROCESSING** pipeline reads millions of records, normalizes category codes, filters malformed records, joins reference tables, groups, and computes revenue. The algorithm can be logically right yet slow or crash with `OutOfMemoryError` due to millions of tiny objects, constantly expanding arrays, intermediate copies, or poorly sized `Map`s. In Java, this usually ties back to three decisions: **boxing primitives into wrappers**, **what gets allocated and for how long**, and **choosing initial capacities for Collections**.

For instance, `long[]` stores many monetary amounts as primitives, whereas `List<Long>` stores **references to `Long` objects**. `Map<String, Long>.merge(...)` is convenient for `SUM`, yet can allocate fresh boxed values on updates. `new ArrayList<>()` grows automatically as elements are added; `new ArrayList<>(100_000)` cuts down resizing if roughly 100,000 elements really will arrive, yet leaves an empty reference block sitting around if only a few hundred arrive. Both under-sizing **and** over-sizing carry costs.

This lesson belongs to the **Collections in Java** chapter, focusing on Java 17, Java Collections, and the Stream API in normalization, filtering, transformation, grouping, joining, and aggregation pipelines. The goal is not “avoiding every object,” but **identifying which objects actually need to stay alive, measuring real costs, and optimizing without breaking correctness** in batch, streaming, parallel, or distributed execution.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **autoboxing**, **unboxing**, primitives, and wrappers in Java, along with their impact on object counts, GC, and `NullPointerException`.
2. Spot constructs that trigger boxing: `List<Long>`, `Map<Key, Long>`, `Stream<Long>`, generic comparators, and `Optional<Long>`.
3. Use `IntStream`, `LongStream`, `DoubleStream`, `mapToLong`, `comparingLong`, and primitive arrays where appropriate.
4. Analyze allocations **per record**, **per group key**, **per batch**, **per window**, and **per request**; separate short-lived intermediates from long-lived state.
5. Choose initial capacities for `ArrayList`, `HashMap`, `HashSet`, `ArrayDeque`, and related structures grounded in measured data.
6. Distinguish `size`, **capacity**, **load factor**, resize thresholds, and **actual memory usage**; never mistake an estimate for an exact byte guarantee.
7. Balance pre-sizing and backpressure against heap budgets, key counts, variable payloads, and latency.
8. Write Java 17 demonstrating deduplication and `SUM/COUNT` with internal mutable accumulators emitting immutable results, reconciled against the Stream API.
9. Use JFR, GC logs, heap profilers, and disciplined benchmarks to evaluate allocation rate, latency, and throughput.
10. Avoid memory optimizations that break correctness of dedup, joins, currencies, window state, retries, or publication.

## 2. Cost Model: Data, Structures, and Lifetimes

When designing collections for a pipeline, do not start with “should I use `HashMap` or `ArrayList`?” Ask:

- **Data unit:** how many records, bytes, and group keys?
- **Lifetime:** do objects live only inside one loop or survive across checkpoints/windows?
- **Data types:** are values `long`, `Long`, primitive arrays, multi-field objects, or byte payloads?
- **Access patterns:** append, lookup, scan, sort, dedup, keyed update, or FIFO?
- **Concurrency:** single owner thread or multiple coordinating workers?
- **Resource thresholds:** heap, RSS, in-flight bytes, GC, latency, and sink capacity?

A typical cost map:

```mermaid
flowchart LR
    A[Source events] --> B[Parse + normalize]
    B --> C[Filter / dedup]
    C --> D[Join / enrichment]
    D --> E[Group / aggregate]
    E --> F[Batch / publish result]
    B -.-> G[Temporary objects]
    C -.-> H[Dedup Map/Set]
    D -.-> I[Reference Map / join state]
    E -.-> J[Accumulator Map]
    F -.-> K[Output records / buffers]
```

Each region carries a different cost. A `String` created during `normalize` may die almost immediately if unused; yet that exact `String` retained as a `HashMap` key can live throughout the batch or across many checkpoints. A `long[2]` accumulator allocates **one object per key**, whereas `new Stats(...)` on every event can allocate **one object per update**, unless the JVM eliminates the allocation at runtime.

### 2.1. Approximate Memory Budgeting Model

```text
Memory ≈ retained payload
       + object headers and fields
       + references / hash table / list backing arrays
       + intermediate copies and serialization buffers
       + state / checkpoint / concurrency overhead
       + safety headroom
```

This is a budgeting model, **not** an exact heap-byte formula. Object headers, alignment, reference width, compressed oops, garbage collectors, and JVM flags alter object footprints; JVM allocation optimizations also affect actual bytes.

## 3. Primitives vs. Wrappers: What Is the Difference?

Java has primitive types such as `int`, `long`, `double` and corresponding wrapper classes `Integer`, `Long`, `Double`. A primitive holds a **value**; a wrapper variable holds an **object reference** (unless a JVM optimization elides the object at runtime).

```java
long amount = 1_200L;              // Primitive.
Long boxedAmount = amount;          // Autoboxing to Long.
long restored = boxedAmount;        // Unboxing to long.

List<Long> amounts = new ArrayList<>();
amounts.add(amount);                // add(Long): boxing.
long first = amounts.get(0);        // get -> Long, unboxing.
```

Syntactically, `amounts.add(amount)` looks like appending a `long`. In reality, generic `List<E>` accepts reference types, so `long` converts into `Long` per language semantics.

### 3.1. Why Can Boxing Consume Significant Memory?

Suppose you want to hold one million `long` values:

| Structure | Value Storage | Key Caveat |
|---|---|---|
| `long[]` | 8 bytes per primitive element | Single array header overhead |
| `List<Long>` | Reference array + referenced `Long` objects | Typically much higher object/GC overhead |
| `Map<String, Long>` | Hash table, nodes/entries, key and value refs | Total cost depends on cardinality and capacity |
| `LongStream` | Streams `long`s through primitive pipeline | Terminal operation determines what materializes |

One million `long`s in a primitive array take roughly **8,000,000 bytes of element data**, excluding the array header. `List<Long>` adds the reference array, wrapper objects, and extra overhead; no single fixed byte count applies across all JVMs.

**Be careful:** `Long.valueOf` caches small values (at least -128 through 127 per contract), and JIT escape analysis can eliminate some allocations. Therefore never claim “every boxing operation always allocates a new object” or assume exact byte costs without measuring. For wide-ranging monetary values, still **treat boxing as a potential allocation source**.

### 3.2. Unboxing Nulls

```java
Map<String, Long> totals = new HashMap<>();
Long maybeTotal = totals.get("PHONE");  // May be null.

// Wrong if the key does not exist yet:
// long total = maybeTotal;  // NullPointerException on unbox.

long total = maybeTotal == null ? 0L : maybeTotal;
```

For critical calculations, distinguish:

- Key absent because the group hasn't appeared yet → starting from 0 may fit the contract.
- Key present with missing/invalid data → **never** turn silently into 0.
- Key present with a computed result of 0 → differs from missing or incomplete data.

A convenient fallback in code must never alter report meaning.

### 3.3. Comparing Wrappers and Identity

```java
Long a = 1_000L;
Long b = 1_000L;
boolean sameValue = a.equals(b); // true.

// Never use a == b to compare wrapper values:
// == compares references when both operands are Long.
```

Cache ranges can make `==` “work by luck” on small numbers and silently fail on larger ones. In Collections, use `equals` per contract or unbox to primitives before comparing values.

## 4. Hidden Autoboxing in Everyday Operations

| Code | May Box? | Alternative |
|---|---|---|
| `List<Long>.add(long)` | Yes | `long[]` or suitable primitive structure |
| `Map<Key,Long>.put(key,long)` | Yes | Mutable primitive accumulator per key |
| `map.merge(key,1L,Long::sum)` | Yes on `Long` value/merge output | `computeIfAbsent` updating a `long` field |
| `stream.map(Sale::amountCents)` | Returns `Stream<Long>` when inferred as wrapper | `stream.mapToLong(Sale::amountCents)` |
| `Comparator.comparing(Sale::amountCents)` | May box key for generic comparator | `Comparator.comparingLong(Sale::amountCents)` |
| `Optional<Long>` | Wrapper value | `OptionalLong` when only an integer is needed |
| `Collectors.toList()` after `mapToObj` | Materializes object list | Keep primitive stream / process per record |
| `Collectors.groupingBy(key, summingLong(...))` | Result per key is `Long`; collector also has internal state | Acceptable where suitable; or custom primitive-state collector |

**Do not turn “avoid boxing” into an absolute dogma.** If a `List<Long>` holds only a few dozen items off the hot path, code clarity can outweigh minor allocations. Profile **hot paths** on realistic workloads before changing architecture.

### 4.1. `Map.merge` Is Readable Yet Has Update Overhead

```java
Map<String, Long> sumByCategory = new HashMap<>();
for (Sale sale : sales) {
    sumByCategory.merge(
            sale.category(), sale.amountCents(), Math::addExact);
}
```

This is an illustrative snippet; `Sale` and `sales` are defined in the complete Java example in section 15. `merge` accepts and returns `Long`, creating a **boxing/unboxing path** even though `amountCents` is a `long`. `Math.addExact` catches overflow, yet wrappers still cross the generic boundary.

When record counts per key are huge, you can replace per-update `Long` allocations with a mutable accumulator allocated **once per key**:

```java
final class MutableSum {
    long cents;
    void add(long delta) {
        cents = Math.addExact(cents, delta);
    }
}

Map<String, MutableSum> sums = new HashMap<>();
for (Sale sale : sales) {
    sums.computeIfAbsent(sale.category(),
            ignored -> new MutableSum()).add(sale.amountCents());
}
```

This avoids **wrapper allocations on every update**, though it still allocates `Map` entries, keys, and one `MutableSum` per group. Mutable accumulators must belong to **one thread or an explicit synchronization scope**; sharing `HashMap` and mutable objects inside `parallelStream()` is unsafe.

### 4.2. Wrappers at API Boundaries Can Still Be Appropriate

Standard Java Collections forbid `List<long>` or `Map<String,long>` with primitive type arguments. Therefore common choices are:

- Primitive arrays/buffers for **purely numeric data**.
- `Map<Key, MutableStats>` when grouping by object keys while updating primitive fields.
- `Map<Key, Long>` for small group counts or read-heavy immutable outputs where simplicity wins.
- Specialized **primitive collection** libraries if profiling proves boxing is a bottleneck and dependency/maintenance trade-offs are weighed.

The standard JDK offers no generic primitive `HashMap<long,long>`. Never write primitive type arguments, as they **do not compile** in Java 17.

## 5. Stream API: Where Can You Avoid Boxing?

The Stream API has two families:

- `Stream<T>` for objects/references.
- `IntStream`, `LongStream`, `DoubleStream` for primitives.

Summing cents example:

```java
long total = sales.stream()
        .mapToLong(Sale::amountCents)
        .reduce(0L, Math::addExact);
```

Using `mapToLong` keeps numeric values moving as primitives. `reduce(0L,Math::addExact)` catches `long` overflow, unlike `LongStream.sum()`, which performs unchecked overflow wrapping.

### 5.1. Pipeline Example Materializing Needlessly

```java
// No need to create a List of Longs just to compute a sum:
List<Long> amounts = sales.stream()
        .map(Sale::amountCents)
        .toList();
long total = amounts.stream().mapToLong(Long::longValue)
        .reduce(0L, Math::addExact);
```

This creates a **result list** of boxed wrappers only to read and sum it immediately. When only a sum is needed, reduce directly on the primitive stream.

Note: **intermediate Stream operations do not create a new List at each stage**. Operations like `map`/`filter` are fused/pipelined, while `sorted`/`distinct` and terminals `toList` or `collect` retain state or materialize. Avoid blaming “Streams create lists at every step” without checking which operators are used.

### 5.2. Primitive Comparators

```java
Comparator<Sale> byAmount =
        Comparator.comparingLong(Sale::amountCents);
```

`comparingLong` avoids boxing keys through a generic `Comparable` wrapper comparator. Still, sorting itself needs buffers/swaps and is normally **stateful**; avoiding boxing does not erase `O(n log n)` time or RAM budgets.

### 5.3. `Collectors.summingLong` and `groupingBy`

```java
Map<String, Long> sums = sales.stream().collect(
        Collectors.groupingBy(
                Sale::category,
                Collectors.summingLong(Sale::amountCents)
        )
);
```

`summingLong` uses a primitive mapper and fits many cases. However:

- The resulting `Map<String,Long>` still stores `Long` wrappers.
- Each group also carries internal collector state; exact cost is an implementation/JVM detail.
- `summingLong` uses standard `long` addition per contract; if **overflow detection** is required, write a custom collector/reducer with `Math.addExact` or `BigInteger` per scope.
- `groupingBy` still allocates a hash map and state per key; under high cardinality, **group state memory** dwarfs addition boxing cost.

**Optimizing structures must preserve correctness.** For money, never switch `long` cents to `double` just to use `DoubleStream`. For `AVG`, merge `(sum,count)` instead of averaging per-batch averages.

## 6. How Per-Record Allocations Differ from Per-Key Allocations

Suppose there are `N = 5,000,000` events across only `K = 100` categories.

Allocating a new aggregate object per event:

```text
N records -> can allocate O(N) intermediate Stats.
```

Keeping one mutable accumulator per category:

```text
K groups -> allocates O(K) MutableStats for accumulation.
```

Then building immutable output:

```text
K groups -> allocates O(K) ResultStats at publication.
```

That is why map-side combining/local aggregation saves allocations, yet **not every pipeline collapses to K groups**:

- `dedup` by event ID may require state proportional to `N` unique IDs.
- `COUNT(DISTINCT)` requires exact sets or properly contracted sketches.
- Joins buffering pending events by key/time may retain **multiple records per key**.
- Windowed aggregation retains state proportional to `K × open windows`.
- Fact-per-event outputs must retain each fact until sink acknowledgment.

Never shrink required state down to a tiny accumulator if doing so breaks corrections/retractions or accurate replays.

### 6.1. Categorizing Allocations

| Allocation | Example | Reduction Direction |
|---|---|---|
| Per-event wrapper | `Long.valueOf(amount)` | Primitive hot path / accumulators |
| Per-event immutable copy | `new Stats(count+1,sum+amount)` | Local mutable state, immutable snapshot at publish |
| Per-event normalized key | `trim().toUpperCase(...)` | Canonicalize once at boundary; avoid redundant copies |
| Per-group state | `HashMap<GroupKey,Stats>` | Right key design and cardinality budget |
| Per-window state | `Map<WindowKey,State>` | Watermarks/TTL/late-data policy |
| Per-batch arrays | `ArrayList` backing arrays | Pre-size/flush; cap in-flight batches |
| Per-join lookup | Lookup wrappers and object mappings | Versioned/bounded caches; avoid copying bloated payloads |
| Serialization buffers | `byte[]`, `ByteBuffer` | Controlled reuse, cap outstanding bytes |
| Log formatting | String concatenation per event | Structured/lazy logging, sampled per policy |

Never optimize by dropping business fields needed for audits or idempotency. Cutting allocations and cutting accuracy are two different things.

## 7. Key Normalization: Choosing When Strings Are Allocated

`" Phone "` and `"PHONE"` may represent the same category per contract. Before inserting into `HashMap`, canonicalize consistently:

```java
static String normalizeCategory(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException("Missing category");
    }
    return value.trim().toUpperCase(Locale.ROOT);
}
```

Keep in mind:

- `trim`/`toUpperCase` may allocate new strings when input changes; never guess exact allocation counts without profiling.
- If an upstream input contract already guarantees normalized valid keys, do not re-normalize at every stage.
- `String.intern()` is not a default RAM-saving silver bullet: it alters reference retention and carries intern-table trade-offs, especially with high-cardinality or untrusted keys.
- For small, fixed known domains, `enum` with `EnumMap`/`EnumSet` can be simpler and tighter than long string keys, though watch out for dynamic schemas/categories.
- Across schemas/versions, enforce the **exact same normalization rule on every node**; inconsistent normalization splits groups, not just inflates heap keys.

### 7.1. Avoid Unnecessary Composite Keys via String Concatenation

```java
String key = currency + "|" + category + "|" + businessDay;
```

Convenient, yet allocates a new String per record and risks delimiter collisions if fields contain `|`. Records make key structure explicit:

```java
record GroupKey(String currency, String category, LocalDate day) {}
```

Still, `new GroupKey(...)` can be an **allocation per event** if instantiated on every lookup; Java does not auto-intern records. You can consider reusing canonical key objects within a scope, dictionary IDs, or integer keys once profiled as a hotspot—provided group identity/versioning is never compromised.

## 8. `ArrayList`: size Differs from capacity

`ArrayList` manages an internal reference array. `size()` is the logical element count; **capacity** is how many slots the backing array can hold before resizing.

```java
List<Sale> rows = new ArrayList<>(10_000);
// rows.size() == 0 immediately after construction.
// Initial capacity requested is 10,000, not 10,000 items.
```

When additions exceed capacity, the implementation allocates larger backing storage and copies/moves references accordingly. The Java API promises automatic capacity growth as needed, yet **never build algorithms relying on exact internal growth factors**, as those are implementation details.

### 8.1. When Element Count Is Known Upfront

```java
List<Sale> batch = new ArrayList<>(expectedRecords);
for (Sale row : input) {
    batch.add(row);
}
```

Helpful when `expectedRecords` is reasonably accurate and the batch truly needs to buffer all records before processing. Yet if input is an unbounded stream or needs only a tiny window, pre-sizing an `ArrayList` to hold everything remains a broken design regardless of sizing accuracy.

### 8.2. When Estimates Are Far Too Large

Suppose you write `new ArrayList<>(1_000_000)` for a batch that ends up holding 100 records:

- The backing array requests space for one million references.
- `size()` is only 100.
- The empty tail occupies memory until the list/backing array is reclaimed or replaced.

There is no guarantee GC will shrink a backing array merely because `size()` drops. `clear()` removes elements without guaranteeing capacity reduction. `trimToSize()` can shrink empty space in `ArrayList`, though risks reallocating again if the list keeps growing.

### 8.3. Intentional Use of `ensureCapacity`

`ArrayList.ensureCapacity(minCapacity)` helps when a list is created earlier and element count becomes known later:

```java
ArrayList<Sale> rows = new ArrayList<>();
rows.ensureCapacity(estimatedRecords);
```

This is a **capacity hint**; it neither increases `size` nor adds real elements. Never call `rows.set(i,value)` on unpopulated indices: use `add` or valid initialization.

### 8.4. Different Factories Have Different Contracts

| API | Worth Remembering |
|---|---|
| `new ArrayList<>(n)` | Mutable, requests initial capacity |
| `List.of(a,b,...)` | Unmodifiable, rejects nulls |
| `Stream.toList()` | Unmodifiable result list; no class/capacity guarantees |
| `Collectors.toList()` | No guarantees on List type, mutability, or thread safety |
| `Collectors.toCollection(ArrayList::new)` | Explicitly requests ArrayList implementation |
| `Arrays.asList(array)` | Fixed-size list backed by array |

Pick APIs by mutability, ordering, and update contracts. **Never force unmodifiable results into mutable operations** or treat `Arrays.asList` as an expandable `ArrayList`.

## 9. `HashMap`: Load Factor, Capacity, and Resize Thresholds

`HashMap` maintains **capacity** tied to bucket count, while `size()` is the mapping count. Exceeding the resize threshold triggers table expansion/rehashing, incurring allocation and entry-migration costs.

Common constructors:

```java
Map<String, MutableSum> byCategory =
        new HashMap<>(initialCapacity);

Map<String, MutableSum> custom =
        new HashMap<>(initialCapacity, 0.75f);
```

`0.75` is `HashMap`'s typical **default load factor**; it does not mean “the Map can hold at most 75% elements” at all times. It governs the resize trigger and trades off lookup speed against bucket space. Java 17 implementations typically round table capacity to a **power of two**, though public APIs do not mandate relying on exact bucket counts for performance guarantees.

### 9.1. Estimating Initial Capacity from Mapping Count

Expecting `N` unique keys and load factor `f`, a constructor hint is:

```text
requiredInitialCapacity ≈ ceil(N / f)
```

For `N=100,000` and `f=0.75`:

```text
ceil(100,000 / 0.75) = 133,334
```

In a power-of-two `HashMap` implementation, passing that value can round actual table capacity up to **262,144 buckets**, with a resize threshold distinct from 133,334. Therefore:

- **The `initialCapacity` passed to the constructor is not necessarily the exact bucket count.**
- Over-sizing leaves many empty buckets and can slow iteration in some implementations.
- Offers negligible benefit when actual key count is only a few hundred.
- Size maps based on **unique group keys**, never raw record count.

### 9.2. A Safer Hint Helper for This Lesson

```java
static int initialCapacityForKeys(int expectedKeys) {
    if (expectedKeys < 0) {
        throw new IllegalArgumentException("expectedKeys < 0");
    }
    if (expectedKeys == 0) {
        return 0;
    }
    // ceil(4*n/3) matches load factor 0.75;
    // long arithmetic prevents intermediate overflow.
    long requested = ((long) expectedKeys * 4L + 2L) / 3L;
    if (requested > (1L << 30)) {
        throw new IllegalArgumentException(
                "Estimate too large; must bound or partition");
    }
    return (int) requested;
}
```

This is merely a **heuristic for default HashMap with f=0.75** on workloads that fit in memory. It intentionally rejects unrealistic estimates instead of trying to allocate absurd tables and OOMing. It does not determine actual RAM used by keys, values, nodes, or the JVM.

### 9.3. HashMap Iteration Costs When Heavily Over-Allocated

On common implementations, iterating a `HashMap` scales with both **capacity** and **size**; building a massive map holding just a few entries is not always fast. To preserve insertion order, `LinkedHashMap` is a separate choice adding linked-entry overhead; `HashMap` **makes no order guarantee**.

Do not choose `LinkedHashMap` just because “regular Maps are unordered”: order often does not matter during aggregation, and extra links cost memory. When deterministic order is needed for tests or publication, sort by comparator when **packaging output**, rather than maintaining ordering structures throughout ingestion.

## 10. `HashSet` and Deduplication Cost

`HashSet<String>` conveniently tracks seen IDs:

```java
Set<String> seenIds =
        new HashSet<>(initialCapacityForKeys(expectedUniqueIds));
```

However:

- `expectedUniqueIds` differs from `totalReadAttempts` when sources replay heavily.
- ID dedup requires **stable identity**, retention, and committed processing state; an in-RAM `HashSet` does not guarantee dedup across crashes.
- Holding tens of millions of `String` IDs can consume far more RAM than aggregating a few hundred categories.
- A bit set/`BitSet` is very compact when IDs are **dense integers in a bounded range**, yet does not apply directly to UUIDs or sparse IDs.
- `HashSet` requires stable `equals/hashCode`; mutating key objects after insertion breaks lookups.

### 10.1. Choosing Structures by Dedup Scope

| Scope | Reference Option |
|---|---|
| Small batch, no mid-batch restarts | In-RAM `HashSet<EventId>`, then atomic unit commit |
| Replayable source spanning long horizons | Durable dedup ledger / checkpointed keyed state |
| Small-domain integer IDs | `BitSet` when ID mapping preserves uniqueness |
| Multi-day events with explicit TTL | Time-scoped state store + proper retention/replay contract |
| Approximate cardinality only | Approximate sketch; **never** use to drop transactions |

Bloom filters suffer false positives and are **unsuitable as the sole filter to discard** mandatory financial records. They may serve as a pre-check backed by an exact authoritative store.

## 11. Other Collections Also Need Capacity and Lifecycle Sizing

| Structure | Fits | Risks / Considerations |
|---|---|---|
| `ArrayDeque<E>` | Local FIFO/LIFO, fast push/pop | Not thread-safe; no byte payload cap |
| `ArrayBlockingQueue<E>` | Multi-threaded queue bounded by **element count** | Individual elements can be huge; enforce separate byte budget |
| `PriorityQueue<E>` | Top-k, priority job selection | Cap at `k` elements; comparator and ordering must be exact |
| `EnumMap<K,V>` | Fixed enum key sets | Unsuitable for dynamic/undefined keys |
| `EnumSet<E>` | Enum flag sets | Works with enums only |
| `LinkedList<E>` | Node-based data with matching access patterns | Object/node/reference overhead; rarely faster than ArrayList by default |
| `ConcurrentHashMap<K,V>` | Shared concurrent map access | Per-op atomicity does not make multi-step workflows atomic |
| `TreeMap<K,V>` | Ordered/range queries | Tree node and key comparison costs |

### 11.1. `ArrayDeque` vs. `ArrayBlockingQueue` Play Different Roles

`ArrayDeque` fits **single-threaded** buffers. `ArrayBlockingQueue` supports concurrent producers/consumers with fixed capacity by **entry count**, yet **does not** cap actual byte payloads. For variable-sized records, pair it with a byte budget (e.g., semaphore/weighted limiter) covering already-dequeued items still in-flight.

### 11.2. Top-k Does Not Always Require Full Sorting

When needing only the 100 largest orders out of 10 million:

- `stream.sorted(...).limit(100)` can still incur large sort/state costs depending on engine execution.
- A `PriorityQueue` bounded to 100 elements gives `O(k)` selection memory and `O(n log k)` streaming time, provided comparators, tie-breakers, and eviction rules are right.

Never sacrifice tie accuracy or global ordering requirements, and never swap exact top-k for approximate top-k unless contracted.

### 11.3. Thread Safety Does Not Equal Exactly-Once

`ConcurrentHashMap` solves part of concurrent access, yet does not automatically:

- Write source offsets and results in the same transaction;
- Recover state after crashes;
- Prevent cross-machine event replays;
- Enforce join/window ordering;
- Publish atomic snapshots.

Avoid optimizing with one shared mutable map when **partition-local ownership + merge** is easier to verify.

## 12. Size by Distribution, Not Just Averages

Consider a dataset with:

```text
1,000,000 records
100 normal categories
A small burst of malformed records generating 200,000 bogus keys
```

Estimating `expectedKeys=100` and letting the map grow to 200,100 keys triggers heavy resizing, GC, and memory spikes. Conversely, pre-sizing for 200,100 keys on clean datasets wastes empty buckets.

Measure:

- `records_per_batch_p50/p95/max`.
- `unique_keys_per_batch_p50/p95/max`.
- `key_length_bytes` and payload bytes, not just counts.
- `key_skew`: hot keys receiving disproportionate events stress CPU even with few unique keys.
- `resize/rehash cost` via profilers or benchmarks.
- `heap_used/allocated_bytes_per_record` before and after changes.

**Never pre-size by `N` when a collection retains only the small `K` subset.** For `groupBy(category)`, estimate from **categories**, not total events.

### 12.1. When Counts Are Unknown Ahead of Time

A pragmatic policy:

1. Start with a modest, sensible capacity instead of committing all RAM.
2. Track actual key counts and bytes.
3. Enforce item/byte caps on queues or potentially unbounded state.
4. Flush/split/partition or spill when approaching memory budgets.
5. Benchmark several candidate capacities against production-like distributions.

Hard memory limits **cannot be guaranteed** merely via `new HashMap<>(n)` or `new ArrayList<>(n)`: capacity counts slots, not true bytes of the object graph.

## 13. Balancing Pipeline RAM and Latency

Suppose a worker has a measured object heap budget of `1,024 MiB`:

| Item | Illustrative Budget |
|---|---:|
| Runtime/baseline and reference mappings | 250 MiB |
| Dedup/join/window state | 300 MiB |
| In-flight batches/serialization | 120 MiB |
| Headroom and GC variance | 150 MiB |
| **Remaining for other collections/buffers** | **204 MiB** |

`1024 - 250 - 300 - 120 - 150 = 204 MiB`. This only budgets **within one heap boundary**. The process/container also uses native memory, thread stacks, JIT, and off-heap I/O buffers, requiring a separate **RSS/container** budget.

### 13.1. Do Not Exhaust Memory Just to Avoid Resizing

Pre-allocating an `ArrayList` for one million slots when holding 10,000 leaves wasted array slots competing with dedup/window state. You save a few resizes while worsening GC and peak heap.

### 13.2. Queue Capacity Differs from Batch Size and Request Concurrency

| Concept | What It Caps |
|---|---|
| `ArrayList(initialCapacity)` | Initial backing array size; **does not cap max size** |
| `ArrayBlockingQueue(capacity)` | Max elements in queue |
| `maxBatchRecords` | Records per flush |
| `maxBatchBytes` | Bytes per batch |
| `inFlightRequests` | Unfinished sink/API requests |
| `outstandingPayloadBytes` | Bytes from receipt until payload is released/committed |

Never confuse pre-allocation with backpressure. `ArrayList<>(100)` still grows to millions of elements if producers keep calling `add`. Load throttling requires **hard bounds, block/reject/pause signals, and durable upstream retention**.

## 14. Costs in Batch, Streaming, and Distributed Execution

### 14.1. Finite Batch

Batches may know sizes from file line counts, manifests, or partition metadata, letting you size an `ArrayList` or `HashMap` per chunk:

```text
Chunk 0 -> parse/normalize -> partial aggregate -> commit
Chunk 1 -> parse/normalize -> partial aggregate -> commit
...
```

Watch out for:

- Never read a multi-GiB file into `List<Sale>` just to learn its size.
- Split chunks by both record count **and bytes** when payloads vary in size.
- When partial aggregates merge cleanly, hold state by **K keys** instead of N records.
- Cross-chunk deduplication needs cross-chunk state/ledgers; never wipe sets and let duplicates slip through.
- Tag run/partition/version so retries never double-count partials.

### 14.2. Continuous Streaming

Streaming has no “final record count” to pre-allocate up front:

- Bounded queues/in-flight budgets matter far more than massive pre-sizing.
- Keyed state for dedup/joins/windows must expire by valid watermarks, TTLs, and retention.
- Slow watermarks keep many windows open, swelling `HashMap/Set` memory even when queues look shallow.
- `HashMap` resizing during traffic bursts causes CPU/latency spikes; pre-size **per partition/window** from measured distributions.
- Pre-sizing every few-minute window for an entire day's keys wastes huge memory.

Crucially, **never evict state early just to save allocations** while late events can still update/retract results. Corrupted outputs are never a valid trade-off for throughput.

### 14.3. Distributed Processing

With `W` workers, each allocating `M_map`:

```text
TotalMapBudget ≈ W × M_map
```

Autoscaling from 8 to 32 workers quadruples total preallocated heap if each worker keeps the same static capacity, even though data spreads thinner and **each worker sees fewer records**.

Also account for:

- Network/shuffle buffers, serializers, and data locality.
- Replicated reference/broadcast join copies per worker.
- Mapper-local combine state and reducer state.
- Skew: one hot key dominates state on a single reducer.
- Retries/speculative attempts holding duplicate object graphs simultaneously.
- Checkpoint/snapshot copies during state persistence.

**More workers do not always mean less RAM.** Actual consumption depends on reference replicas, empty partitions, checkpoints, GC, and per-JVM overhead.

## 15. Complete Java 17 Example: Cutting Boxing on the Hot Aggregation Path

This example processes six valid business events (including one negative correction) plus two redeliveries:

```text
E1 USD PHONE  +1200
E2 USD BOOK    +700
E3 USD PHONE   -100
E4 USD LAPTOP +2500
E5 USD BOOK    +300
E6 USD PHONE   +500
Replays of E1 and E3 (same ID/content)
```

Contracts:

- `eventId` identifies an immutable event; retries with the same ID/payload **never add a second time**.
- Same ID with differing payload is a **conflict**, never silently ignored.
- `amountCents` is `long`, all in `USD`, guarded against overflow via `Math.addExact`.
- `category` is uppercased in-JVM; outputs aggregated per category.
- HashMaps use estimates for **distinct ID count** and **distinct group count**. Bad estimates affect only efficiency, **never drop records**.
- Mutable accumulators live strictly inside one method on **one thread**. Published output is an immutable record/map.

To clarify allocation concepts, the program reconciles primitive-accumulator results against a primitive Stream baseline. This is **not a benchmark** and claims no exact byte footprint.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public class CollectionsSizingDemo {
    record Sale(String eventId, String category, long amountCents) {}

    record Totals(long count, long sumCents) {}

    record Summary(
            Map<String, Totals> byCategory,
            long uniqueEvents,
            long duplicateAttempts
    ) {
        Summary {
            byCategory = Map.copyOf(byCategory);
        }
    }

    // Only one accumulator object per distinct group key.
    static final class MutableTotals {
        private long count;
        private long sumCents;

        void add(long amount) {
            long newCount = Math.addExact(count, 1L);
            long newSum = Math.addExact(sumCents, amount);
            count = newCount;
            sumCents = newSum;
        }

        Totals snapshot() {
            return new Totals(count, sumCents);
        }
    }

    static int initialCapacityForKeys(int expectedKeys) {
        if (expectedKeys < 0) {
            throw new IllegalArgumentException("expectedKeys < 0");
        }
        if (expectedKeys == 0) {
            return 0;
        }
        long requested = ((long) expectedKeys * 4L + 2L) / 3L;
        if (requested > (1L << 30)) {
            throw new IllegalArgumentException(
                    "Estimate too large: must chunk/partition");
        }
        return (int) requested;
    }

    static String normalizeCategory(String category) {
        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException("Missing category");
        }
        String normalized =
                category.trim().toUpperCase(Locale.ROOT);
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("Blank category");
        }
        return normalized;
    }

    static Summary summarize(
            Iterable<Sale> input,
            int estimatedDistinctIds,
            int estimatedGroups
    ) {
        Map<String, Sale> acceptedById =
                new HashMap<>(
                        initialCapacityForKeys(estimatedDistinctIds));

        Map<String, MutableTotals> accumulators =
                new HashMap<>(
                        initialCapacityForKeys(estimatedGroups));

        long unique = 0L;
        long duplicate = 0L;

        for (Sale sale : input) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid event identity");
            }

            Sale previous = acceptedById.putIfAbsent(
                    sale.eventId(), sale);
            if (previous != null) {
                if (!previous.equals(sale)) {
                    throw new IllegalStateException(
                            "Duplicate ID with different payload");
                }
                duplicate = Math.addExact(duplicate, 1L);
                continue;
            }

            String key = normalizeCategory(sale.category());
            MutableTotals totals = accumulators.computeIfAbsent(
                    key, ignored -> new MutableTotals());
            totals.add(sale.amountCents());
            unique = Math.addExact(unique, 1L);
        }

        Map<String, Totals> output = new TreeMap<>();
        accumulators.forEach((key, value) ->
                output.put(key, value.snapshot()));

        // Export retains only immutable Totals for K groups.
        return new Summary(output, unique, duplicate);
    }

    static long checkedTotal(Map<String, Totals> results) {
        return results.values().stream()
                .mapToLong(Totals::sumCents)
                .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<Sale> unique = List.of(
                new Sale("E1", " phone ", 1200L),
                new Sale("E2", "book", 700L),
                new Sale("E3", "phone", -100L),
                new Sale("E4", "LAPTOP", 2500L),
                new Sale("E5", "BOOK", 300L),
                new Sale("E6", "Phone", 500L)
        );

        // Exact record count known in example -> pre-size list.
        List<Sale> attempts = new ArrayList<>(unique.size() + 2);
        attempts.addAll(unique);
        attempts.add(unique.get(0)); // Replay E1.
        attempts.add(unique.get(2)); // Replay E3.

        // ID estimate differs from category estimate!
        Summary summary = summarize(attempts, 6, 3);

        long baseline = unique.stream()
                .mapToLong(Sale::amountCents)
                .reduce(0L, Math::addExact);
        long aggregateTotal = checkedTotal(summary.byCategory());
        if (baseline != aggregateTotal
                || summary.uniqueEvents() != 6L
                || summary.duplicateAttempts() != 2L) {
            throw new AssertionError("Dedup/SUM mismatch");
        }

        System.out.println("unique=" + summary.uniqueEvents());
        System.out.println("duplicateAttempts="
                + summary.duplicateAttempts());
        System.out.println("totalCents=" + aggregateTotal);

        Map<String, Totals> ordered =
                new TreeMap<>(summary.byCategory());
        ordered.forEach((category, totals) ->
                System.out.println(category
                        + " count=" + totals.count()
                        + " sumCents=" + totals.sumCents()));

        // Primitive array avoids List<Long> when only summing.
        long[] amounts = {1200L, 700L, -100L, 2500L, 300L, 500L};
        long arrayTotal = java.util.Arrays.stream(amounts)
                .reduce(0L, Math::addExact);
        if (arrayTotal != baseline) {
            throw new AssertionError("Primitive array mismatch");
        }
    }
}
```

Expected output:

```text
unique=6
duplicateAttempts=2
totalCents=5100
BOOK count=2 sumCents=1000
LAPTOP count=1 sumCents=2500
PHONE count=3 sumCents=1600
```

`1200 + 700 - 100 + 2500 + 300 + 500 = 5100` cents. `summarize` allocates **one accumulator per category**, avoiding new `Long` objects per addition. `acceptedById` retains `Sale` objects to catch same-ID payload conflicts, so its RAM still scales with **unique IDs**.

### 15.1. Why Is `computeIfAbsent` Helpful Here?

```java
MutableTotals totals = accumulators.computeIfAbsent(
        key, ignored -> new MutableTotals());
totals.add(sale.amountCents());
```

On a single-threaded `HashMap`, the mapping function allocates only when a key is unseen; subsequent events update primitive fields in place. This eliminates allocating fresh `Totals`/`Long` wrappers per record **on the aggregate update path**, though it does not eliminate allocations in parsing/normalization/dedup.

Never drop this snippet into `parallelStream().forEach(...)` over a shared `HashMap`. Under parallel execution, use thread-confined partial maps and merge properly, or a verified synchronization design.

### 15.2. What This Code Does **Not** Guarantee

1. **No external source/broker, checkpoint, database transaction, or sink.** It checks arithmetic solely in a single Java run.
2. `acceptedById` does not survive restarts; production needs durable dedup state/ledgers matching replay horizons.
3. `List<Sale> unique` and `attempts` sit in RAM for illustration. Production pipelines can stream from `Iterator`/connectors without materializing everything.
4. Category `String`s may still allocate inside `normalizeCategory`; actual costs require JFR/heap profiling.
5. The capacity helper is a heuristic for default `HashMap`, not a byte guarantee or zero-resize promise across implementations.
6. `MutableTotals` is safe only when owned by a single thread or synchronization scope.
7. An exception mid-update prevents returning output, yet does not represent real system transactions/rollbacks.
8. `CORRECTION -100` acts as a valid delta in the example without revision tracking or subtracting an old fact; real business logic requires identity/revision/retraction.
9. Handles only one currency with no joins. Multi-currency or versioned-reference pipelines must include all grain dimensions in keys/outputs.
10. `Map.copyOf` returns an unmodifiable map view without deep-copying mutable values; here `Totals` is an immutable record.
11. Does not measure throughput/GC/allocated bytes or run JMH; logical correctness alone does not prove peak performance.

## 16. Comparing Two Grouping Strategies

### 16.1. Grouping Retaining All Records

```java
Map<String, List<Sale>> grouped =
        sales.stream().collect(Collectors.groupingBy(Sale::category));
```

Suitable when full records really are needed for subsequent joins, ordering checks, or non-mergeable logic. When only `SUM/COUNT` is needed, however:

- Each group allocates a list and backing storage.
- All record references remain pinned at least until `grouped` is released.
- Retained objects/bytes scale with `N`, not merely `K`.

### 16.2. Grouping Retaining Only Mergeable State

```java
Map<String, MutableTotals> grouped = new HashMap<>();
for (Sale row : sales) {
    grouped.computeIfAbsent(
            row.category(), ignored -> new MutableTotals()
    ).add(row.amountCents());
}
```

Here state scales with group count `K` rather than record count `N` (excluding where `sales` lives and key normalization). However, it **cannot reconstruct individual original events**. If corrections can reclassify an old event's category, retain facts/revisions or retraction mechanisms instead of optimizing away necessary state.

### 16.3. Compare Allocations Only Across Identical Output Semantics

Never benchmark `groupingBy` retaining full records against per-key `SUM` and declare the second “always better” when the two have **different output contracts**. Compare implementations performing the exact same work on the same schema, inputs, cardinality, and ordering/exception semantics.

## 17. Optimizing Allocations Under Concurrency

### 17.1. Thread-Local Accumulators and Per-Partition Reduction

One way to minimize contention:

```text
Partition 0 -> private Map<Category, MutableTotals>
Partition 1 -> private Map<Category, MutableTotals>
Partition 2 -> private Map<Category, MutableTotals>

After each partition finishes:
  merge SUM/COUNT by key
  -> immutable result snapshot
```

Benefit: every mutable map has a **single owner**, eliminating hot-path locking. Trade-off: with `P` partitions and `K` keys appearing per partition, accumulators can reach `P × K`, trading higher memory for lower CPU contention.

### 17.2. Parallel Streams Can Add Memory and Task Overhead

`parallelStream()` helps on certain large CPU-bound datasets, yet:

- Splitting/merging partial state triggers extra allocations.
- Preserving ordering or synchronizing non-thread-safe collectors adds overhead.
- Concurrent tasks hitting databases/APIs can overwhelm downstream resources.
- Shared mutable state still demands strict thread safety.
- Differing `double` addition order alters rounding; `long` overflow needs policy.

Evaluate by committed throughput, GC, p95/p99 latency, and correctness under real workloads—not thread count alone.

### 17.3. Never Submit Unbounded Tasks

Calling `ExecutorService.submit` per record across millions of events floods `Future`s, closures, and queue entries. Even tiny tasks add huge allocation and backlog pressure. Bound **in-flight task counts and byte budgets**, batch sensibly, backpressure the source, and avoid copying payloads per task.

## 18. Benchmarking: Prove Optimizations Instead of Guessing

A solid benchmark distinguishes:

- **Throughput:** records/sec or bytes/sec.
- **Latency:** end-to-end and per-stage p50/p95/p99.
- **Allocation rate:** bytes allocated per record or MB/s.
- **Peak live heap:** live objects retained under load.
- **GC:** pause times, frequency, allocation pressure.
- **CPU:** serialization, hashing, normalization, boxing, resizing.
- **Correctness:** reconciling outputs before and after optimization.

### 18.1. Practical Tools

| Tool / Technique | Best Suited For |
|---|---|
| **Java Flight Recorder (JFR)** | Observing allocations, GC, CPU, exceptions, and JVM events |
| **Java Mission Control (JMC)** | Analyzing JFR recordings |
| **GC logs** | Inspecting pause/heap/collector behavior |
| **Heap dumps/profilers** | Identifying object graphs and retained memory |
| **JMH** | Microbenchmarking with proper warmup, forks, and blackholes |
| **End-to-end load tests** | Measuring queues, sink throughput, p99, backpressure, and publication |

Never treat a single `System.nanoTime()` loop as a reliable benchmark. JIT warmup, dead-code elimination, GC, CPU frequency scaling, caching, tiny datasets, and input construction inside the loop skew conclusions.

### 18.2. Example Observation Flags

A Java 17 JVM can enable GC logging in a test environment:

```text
java -Xms512m -Xmx512m -Xlog:gc* CollectionsSizingDemo
```

Or capture a JFR recording using supported JDK options:

```text
java -XX:StartFlightRecording=filename=collections-sizing.jfr,duration=60s CollectionsSizingDemo
```

These commands **illustrate tool selection**, not actual measurements from this lesson. The demo holds only a few records and carries no benchmark significance; real benchmarking needs production-like distributions and scale. Some JFR events rely on sampling/thresholds, so interpret recordings accurately instead of treating every event as an exact count of every allocation.

### 18.3. Test Matrix Keeping Semantics Identical

| Variant | Input / Semantics | What to Compare |
|---|---|---|
| A — `Map<Key,Long>.merge` | SUM per key, overflow-checked long | Allocations/record, throughput |
| B — `Map<Key,MutableTotals>` | SUM/COUNT per key, identical event set | Objects/group, CPU/GC |
| C — `groupingBy + summingLong` | SUM per key over non-overflowing set | Collector state, throughput |
| D — `long[]` for pure vectors | Numeric values only, identical reduction | Payload/heap and scan speed |
| E — Unsized ArrayList | Same N records, same lifetime | Resizes, peak live heap |
| F — Appropriately pre-sized ArrayList | Same N records | Throughput and memory |
| G — HashMap pre-sized from K | Same unique key distribution | Resizes, iteration, allocations |

Across `A/B/C`, if data can overflow or contain corrections, enforce **identical processing contracts**; never claim an optimization is “faster” after dropping overflow checks.

## 19. Step-by-Step Sizing Process for a Pipeline

### Step 1 — Identify Stored Units and Scope

Does `ArrayList` hold one 1,000-record batch or all events from 24 hours? Is `HashMap` keyed by category, customer, or event ID? Measure `N` in the **exact unit stored by the collection**.

### Step 2 — Measure Real Distributions

Sample across peak hours, source types, versions, and partitions; measure records/bytes, unique key counts, key lengths, and hot-key skew. Never extrapolate blindly from a single mean.

### Step 3 — Pick Safe Candidates

- For batches of known size N that will be buffered completely, consider `new ArrayList<>(N)`.
- For maps expecting K keys, calculate initial capacity from K / load factor.
- For unbounded inputs, enforce explicit queue/batch/state caps rather than pre-sizing for “a whole year of events.”
- For huge state, consider partitioning, spilling, persistent state backends, or algorithmic changes.

### Step 4 — Budget the Entire Object Graph

Include keys/values, backing arrays, active batches, join/dedup/window state, serialization buffers, output snapshots, checkpoint copies, thread stacks, and native buffers at the right boundaries.

### Step 5 — Benchmark With Identical Results

Compare before and after via JFR/GC logs/JMH and end-to-end tests. Reconcile baseline counts/SUMs by event IDs, currency, group, and window; **keep optimizations only when outputs match identically**.

### Step 6 — Guard Production

Alert on allocation rate, live heap, p99 latency, GC pauses, queue depth/bytes, map cardinality, checkpoint lag, OOM/restarts, and sink backpressure. When real data exceeds estimates, handle overflow gracefully rather than silently dropping records to keep heap pretty.

## 20. Common Technical and Business Pitfalls

1. **Thinking `List<Long>` stores primitives directly.** It holds references to wrappers.
2. **Claiming boxing always allocates a new object.** Caches and JIT can alter actual runtime allocations.
3. **Comparing two wrappers with `==`.** Compares object identity wrongly.
4. **Unboxing `Map.get` when the key is missing.** Throws `NullPointerException`.
5. **Treating null, 0, and missing business data identically.** Corrupts reports.
6. **Using `map` then `toList` solely to compute a sum.** Materializes unnecessary wrappers/lists.
7. **Assuming every Stream allocates a list per stage.** Only certain stateful/terminal operators materialize or buffer.
8. **Using `DoubleStream` for money to “cut allocations.”** Floating-point introduces business rounding errors.
9. **Using `LongStream.sum` without an overflow policy.** Wraps silently.
10. **Using `Map.merge` on hot keys without measuring boxing.** Can trigger heavy per-update allocations.
11. **Switching to mutable accumulators and sharing them unsynchronized across threads.** Causes data races and lost updates.
12. **Pre-sizing HashMap by event count instead of distinct group key count.** Wastes buckets.
13. **Confusing `ArrayList` `size` with capacity.** `new ArrayList<>(1000)` adds zero items.
14. **Assuming `clear()` always shrinks backing arrays.** Capacity may remain allocated.
15. **Relying on exact internal growth factors or bucket counts.** Implementations vary.
16. **Pre-sizing giant lists/maps to “never resize.”** Triggers OOM or worsens GC.
17. **Treating `ArrayList(initialCapacity)` as a bounded queue.** Size still grows without limit.
18. **Using an in-RAM HashSet for durable deduplication.** Crashes/replays double-count.
19. **Using false-positive Bloom filters to drop transactions.** Risks losing valid records.
20. **Shortening watermarks/TTL solely to save RAM.** Drops valid late events.
21. **Treating ConcurrentHashMap as atomic transactions/publication.** Does not coordinate multiple side effects.
22. **Forcing `parallelStream()` onto a shared HashMap at all costs.** Races and inflates allocations.
23. **Treating a 5-record JMH run or single `nanoTime` loop as a production benchmark.** Skewed by JIT/GC.
24. **Failing to separate per-event from per-key allocations.** Optimizes the wrong hotspot.
25. **Forgetting native RSS/serialization buffers when setting `-Xmx`.** Containers OOM despite free heap.
26. **Trimming objects by stripping event IDs/versions.** Breaks dedup, corrections, and reconciliation.
27. **Measuring throughput without checking per-key SUM/COUNT.** Code can get faster by dropping data.

## 21. Practice Exercises

**Exercise 1 — Primitives vs. wrappers.** Explain why `long[]` avoids per-element wrappers while `List<Long>` crosses a boxing boundary. Name two factors causing actual RAM bytes to vary across machines.

**Exercise 2 — Unboxing null.** A `Map<String,Long>` lacks key PHONE. What happens on `long total = map.get("PHONE")`? Design handling distinguishing missing groups from records missing amounts.

**Exercise 3 — Comparing `Long`s.** Why is `a == b` unreliable for comparing two `Long` values? Write proper value checks and test small vs. large numbers.

**Exercise 4 — Primitive Streams.** Write a pipeline summing `amountCents` via `mapToLong` and `Math.addExact`. Why is this better than materializing `List<Long>` just to sum?

**Exercise 5 — Overflow.** Create a dataset whose sum exceeds `Long.MAX_VALUE`. Compare `sum()` against `reduce(0L,Math::addExact)`. State suitable business numeric types/validations.

**Exercise 6 — Map merge vs. mutable accumulator.** Compute `SUM/COUNT` for 1 million records across 100 keys both ways. Outline measurements for allocations, GC, and correctness without jumping to conclusions before benchmarking.

**Exercise 7 — Group vs. record count.** 5 million events fall into 100 categories. For `HashMap<Category,Accumulator>`, should capacity estimates use 100 or 5 million? What state still scales with N events?

**Exercise 8 — ArrayList.** Describe the difference between `new ArrayList<>(100000)` and a list actually holding 100,000 elements. What does `size()` return right after construction?

**Exercise 9 — Over-preallocation.** Batches normally hold 200 records yet occasionally hit 20,000. Should you always allocate capacity=20,000? Propose experiments and byte caps.

**Exercise 10 — HashMap load factor.** With 100,000 distinct keys and load factor 0.75, compute `ceil(N/f)`. Explain why actual table capacity may differ from that number.

**Exercise 11 — Unique keys skew.** A stream normally has 100 keys yet schema drift introduces 200,000 malformed keys. Beyond resizing from 100, what must the system do to avoid publishing corrupted results?

**Exercise 12 — Canonicalization.** How should categories `"Phone"`, `" PHONE "`, and `"phone"` group per contract? Identify hot-path String allocation costs and a verified optimization.

**Exercise 13 — GroupKey records.** Compare concatenated string keys `currency+"|"+category` against `record GroupKey(currency,category)` on identity, correctness, and allocations. Explain handling components containing `|`.

**Exercise 14 — Mutable accumulators.** Why can `Map<Key,MutableStats>` allocate fewer per-event objects than `Map<Key,Long>.merge`? Can this code be dropped into `parallelStream()` mutating a shared map directly?

**Exercise 15 — Demo code.** Run `CollectionsSizingDemo`. Explain `unique=6`, `duplicateAttempts=2`, total 5,100 cents, and groups BOOK/LAPTOP/PHONE.

**Exercise 16 — Conflicts.** Change one replay record in the demo to share an ID with a different amount. What exception is expected? Why is skipping arbitrarily forbidden?

**Exercise 17 — Bad estimates.** Set `estimatedDistinctIds=1` and `estimatedGroups=1` in the demo. May business results change? What can change in performance?

**Exercise 18 — Streaming dedup.** On process restart, `acceptedById` disappears. Design source replay/checkpoints or a ledger so E1 is never summed again.

**Exercise 19 — Batch vs. streaming.** A batch knows it has 50,000 records; streaming has no end. Compare `ArrayList` sizing vs. buffer/backpressure sizing across both modes.

**Exercise 20 — Byte budgets.** An `ArrayBlockingQueue` has capacity 1,000 where each record ranges from 1 KiB to 1 MiB. Why is entry count insufficient to bound RAM? Propose a byte budget covering dequeued in-flight items too.

**Exercise 21 — Top-k.** You need the 100 largest orders out of 10 million. Compare sorting everything vs. a `PriorityQueue` bounded to 100; note tie-breaking and correctness.

**Exercise 22 — Distributed sizing.** Each worker pre-allocates a 32 MiB Map. Scaling from 8 to 32 workers, how does total budget shift? Why might key counts per worker shrink?

**Exercise 23 — JFR.** Design before/after measurements switching `Map<Key,Long>` to mutable accumulators using allocation/record, peak heap, GC pauses, and p99 latency. How do you avoid drawing conclusions from 6-record inputs?

**Exercise 24 — JMH.** Explain why warmup, forks, and identical semantics matter. Why is benchmarking `groupByKey` retaining all events against per-key `SUM` unfair?

**Exercise 25 — Window state.** A keyed stream retains 10,000 keys across 12 open windows. Explain how state grows by `K × W`. When watermarks lag, why can't windows be evicted early just to free RAM?

**Exercise 26 — Data correctness.** Use `Math.addExact` to catch overflow summing cents and counts. Design reconciliation of totals by currency, category, and source snapshot after optimizing allocations.

### Hints for Exercise 10 and Exercise 22

**Exercise 10:**

```text
N = 100,000
f = 0.75
ceil(N / f) = ceil(133,333.333...) = 133,334
```

This is a **constructor hint**, not a guarantee of exact bucket count. On common Java 17 implementations, table size rounds up to a power of two.

**Exercise 22:**

```text
8 workers × 32 MiB  = 256 MiB
32 workers × 32 MiB = 1,024 MiB = 1 GiB
```

If workload distributes evenly, each worker after scaling holds fewer events and keys. Failing to adjust pre-sizing inflates heap wasted on empty tables even though total data stayed constant.

## 22. Key Takeaways

**Boxing, allocations, and initial sizing are three measurable, controllable cost drivers—yet never optimize by trading away correctness.** Use primitives on hot numeric paths, avoid materializing unneeded `List<Long>`s, consider owned mutable accumulators when keys receive heavy updates, and emit immutable snapshots at publication boundaries. Properly pre-sized `ArrayList`/`HashMap`s cut expensive expansions, while heavy over-sizing wastes heap and worsens GC pressure.

In **DATA_PROCESSING**, size by **records, distinct keys, bytes, and lifetimes**, not collection class names alone. In batch, you can pre-size individual chunks; in streaming, cap state/queues via watermarks, TTL, and contracted backpressure; in distributed execution, budget **per worker and cluster-wide**. Measure with JFR, GC logs, and realistic workloads, reconcile `SUM/COUNT` by event ID, currency, and group/window, and test retries/corrections. Successful optimization produces a pipeline that **allocates sensibly less, keeps all required state, never OOMs, and still publishes accurate, recoverable, verifiable results**.

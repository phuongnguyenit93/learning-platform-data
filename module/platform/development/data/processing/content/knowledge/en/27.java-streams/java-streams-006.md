# Sorting, Deduplicating, and Limiting Results

> **Chapter:** Java Stream  
> **Module:** DATA_PROCESSING  
> **Language:** Java 17  
> **Focus:** Accurately understand `sorted`, `distinct`, `limit`, and `skip` in Java Streams; determine when they preserve business results, when ordering changes outcomes, how to handle key/version duplicates, and how to verify top-K, pagination, and resource limits.

## Learning Objectives

After studying, you will be able to:

1. Distinguish **encounter order**, order established by a `Comparator`, and worker execution order in sequential/parallel Streams.
2. Sort using `sorted()` or `sorted(comparator)`, apply `Comparator.comparing`, `comparingLong`, `reversed`, and `thenComparing`, and avoid comparator overflow bugs.
3. Understand that `distinct()` uses `equals` (and corresponding hashing), and why **two deliveries of the same business event** are not necessarily equal objects.
4. Distinguish **exact duplicates**, **newer version updates**, **superseded older versions**, and **same-ID/version conflicts**, and formulate verifiable deduplication/merge policies.
5. Use `limit`, `skip`, `takeWhile`, `dropWhile`, and `findFirst` with clear understanding of ordered/unordered Streams and short-circuiting.
6. Compare **`sorted().limit(k)`**, **`limit(k).sorted()`**, **`distinct().limit(k)`**, and **`limit(k).distinct()`** via concrete counterexamples.
7. Write **Java 17 + Collections/Stream API** code to process a two-partition batch: validate, drop duplicate deliveries, select latest versions with conflict checks, rank deterministically, extract top-K/pages, and reconcile totals per SKU.
8. Analyze complexity, RAM limits, parallel ordered operations, `sorted`/`distinct` buffering, and choosing a heap-based top-K algorithm for large datasets.
9. Recognize the boundary between in-JVM Stream API and **batch, continuous streaming, and distributed processing**, especially for dedup state, time windows, backpressure, checkpoints, and sink idempotency.

## 1. Why are three seemingly simple operations so easy to get wrong?

Suppose an application receives sales events from two partitions and must publish **the three highest-value transactions**. The dataset contains:

- Two identical deliveries of an event at different log positions.
- An older order with a newer version updating the amount.
- Two records with the same `orderId/version` yet **different contents**.
- An invalid record.
- Two valid orders with equal amounts, requiring deterministic ordering.

If you write:

~~~java
List<Order> top3 = orders.stream()
    .distinct()
    .limit(3)
    .sorted(Comparator.comparingLong(Order::amount).reversed())
    .toList();
~~~

the pipeline can fail all **three** requirements:

1. `distinct()` may only drop equal objects, missing two deliveries at different offsets or two versions of the same order.
2. `limit(3)` takes **the first three elements in encounter order** before finding the three largest transactions.
3. The comparator looks only at amount, leaving tied amounts without an explicit business tie-breaker.

The right mindset is **define the output before chaining operators**:

~~~text
Fixed source with manifest
  → validate records
  → reconcile exact duplicates / versions / conflicts
  → build canonical event set
  → sort by descending amount, ascending ID
  → take top-K or page
  → reconcile record counts and results before publishing
~~~

In **DATA_PROCESSING**, normalization, filtering, transformation, join, grouping, and aggregation steps must have **explicit order and identity**. The Stream API provides powerful operators, yet does not inherently know which business record to keep when updates or conflicts occur.

## 2. Overview of the three intermediate operations

`sorted`, `distinct`, and `limit` are **intermediate operations**: they return a new Stream, not the final result yet.

~~~java
List<Integer> input = List.of(5, 2, 5, 3, 1);

List<Integer> result = input.stream()
    .distinct()
    .sorted()
    .limit(3)
    .toList();
// [1, 2, 3]
~~~

| Step | Type | Data in example | Meaning |
| --- | --- | --- | --- |
| `input.stream()` | Source | `[5,2,5,3,1]` | Starts traversal with encounter order |
| `.distinct()` | Stateful intermediate | `[5,2,3,1]` | Drops duplicate values by equality |
| `.sorted()` | Stateful intermediate | `[1,2,3,5]` | Sorts by natural order |
| `.limit(3)` | Short-circuiting intermediate | `[1,2,3]` | Keeps at most the first three elements |
| `.toList()` | Terminal | Result list | Triggers traversal, produces unmodifiable list |

A pipeline may **not traverse or invoke every lambda** the way you imagine due to lazy evaluation, optimizations, and short-circuiting. `sorted` and `distinct` may retain state for many elements; `limit` can stop early, yet **cannot always avoid work in preceding stages**.

### 2.1. Relationship diagram

~~~mermaid
flowchart LR
    S["Ordered source"] --> V["Validate & select population"]
    V --> D["Dedup per contract"]
    D --> O["Sort by total-order comparator"]
    O --> K["Limit/Skip as needed"]
    K --> T["Terminal: toList/collect/count"]
    T --> R["Reconcile & emit results"]
~~~

**There is no one fixed order for every pipeline.** For instance, placing `filter` before `sorted` is often beneficial by shrinking the dataset to sort, yet only valid when filtering preserves semantics before sorting. Placing `limit` before `sorted` changes whole-set top-K into top-K of a prefix.

### 2.2. A Stream is not a new List

~~~java
Stream<Integer> pipeline = input.stream()
    .distinct()
    .sorted()
    .limit(3);

// No result List exists yet.
List<Integer> values = pipeline.toList();
// The Stream above is now consumed: do not call a second terminal.
~~~

When both `count` and `top3` are needed, create two **fresh Streams from a re-traversable source**, or use a suitable composite collector. For single-read I/O sources, use explicit buffering, collectors, or chunking rather than reusing the old Stream.

## 3. Encounter order: what order is actually guaranteed?

**Encounter order** is the element order of a source/pipeline when marked ordered. It differs from:

- **Sort key** order established by a `Comparator`.
- Order in which lambdas are invoked across different threads.
- Event-time or commit-time order in a distributed source.

| Source | Reliable encounter order? | Notes |
| --- | --- | --- |
| `List` / `ArrayList` | Yes, positional | Provided source is not mutated during traversal |
| `LinkedHashSet` | Yes, insertion order per contract | Does not imply business timestamps |
| `TreeSet` | Yes, set comparator order | Elements comparing as 0 may be treated as duplicates by set |
| `HashSet` | No order contract | Do not use `limit` to take "the first 3" for business |
| `IntStream.range(0,n)` | Yes, indexed | Useful for explicit indexing |
| Sequential `Files.lines(...)` | Yes, line sequence | Close stream via try-with-resources |
| `Stream.generate(...)` | Not usable as business order | Supplier may be unbounded |

### 3.1. Ordered does not mean sorted

~~~java
List<Integer> input = List.of(9, 2, 7);
List<Integer> order = input.stream().toList();
// [9, 2, 7] — ordered, yet NOT sorted.

List<Integer> sorted = input.stream()
    .sorted().toList();
// [2, 7, 9] — sorted by natural order.
~~~

### 3.2. `unordered()` removes ordering constraints, it does not shuffle randomly

~~~java
Set<Integer> ids = Set.of(10, 20, 30, 40);

List<Integer> anyTwo = ids.stream()
    .unordered()
    .limit(2)
    .toList();
// No guarantee of always picking the same two IDs in a specific order.
~~~

`unordered()` is not `shuffle()`. It allows downstream operations to relax encounter-order constraints. Use it only when **any n elements** are valid under the contract.

### 3.3. Event-time order differs from source-offset order

~~~text
P0 offset 10: eventTime=10:04
P0 offset 11: eventTime=10:01
P1 offset  7: eventTime=10:03
~~~

A batch may run `sorted` by `eventTime` for presentation reporting. Yet a keyed state machine must apply **entityVersion** per contract; blindly sorting by event time can scramble business sequences. Nor can P0 and P1 offsets be **compared globally** to infer which event happened first.

**Choose ordering criteria from the business contract**, not arbitrarily just because Stream offers `.sorted()`.

## 4. `sorted()`: natural order and Comparator

### 4.1. Natural order

~~~java
List<Integer> numbers = Stream.of(8, 2, 8, 1)
    .sorted()
    .toList();
// [1, 2, 8, 8]

List<String> codes = Stream.of("PEN", "BOOK", "ERASER")
    .sorted()
    .toList();
// [BOOK, ERASER, PEN]
~~~

No-arg `sorted()` uses natural ordering. If elements **do not implement `Comparable`**, the pipeline can throw `ClassCastException` when the terminal performs comparisons.

Never assume natural lexicographic string ordering handles cases like `"version10"` vs `"version2"`, multi-format dates, accented strings, or formatted text amounts. **Parse/normalize to proper types** and supply an explicit comparator.

### 4.2. Comparator by property

~~~java
record Item(String id, long amountVnd) {}

List<Item> items = List.of(
    new Item("B", 120L),
    new Item("C", 200L),
    new Item("A", 120L)
);

Comparator<Item> byAmountDescThenId =
    Comparator.comparingLong(Item::amountVnd)
        .reversed()
        .thenComparing(Item::id);

List<String> rank = items.stream()
    .sorted(byAmountDescThenId)
    .map(item -> item.id() + ":" + item.amountVnd())
    .toList();
// [C:200, A:120, B:120]
~~~

The **tie-breaker** `thenComparing(Item::id)` ensures deterministic order when amounts tie. Place `reversed()` **before** `thenComparing` when amount should descend while ID ascends.

### 4.3. The trap of calling `reversed()` on the entire comparator

~~~java
Comparator<Item> descendingBoth =
    Comparator.comparingLong(Item::amountVnd)
        .thenComparing(Item::id)
        .reversed();
~~~

This comparator reverses **both amount and ID**; for two equal-amount items, the larger ID comes first. It **differs** from:

~~~java
Comparator<Item> descendingAmountAscendingId =
    Comparator.comparingLong(Item::amountVnd)
        .reversed()
        .thenComparing(Item::id);
~~~

Always write a test with **two items sharing the primary key**. On datasets without ties, comparator bugs often stay hidden.

### 4.4. Never subtract numbers to build a comparator

Wrong:

~~~java
Comparator<Integer> unsafe = (a, b) -> a - b;
~~~

If `a=Integer.MIN_VALUE` and `b=1`, subtraction overflows `int`, breaking comparison ordering. Use instead:

~~~java
Comparator<Integer> safe = Integer::compare;

Comparator<Item> byAmount =
    Comparator.comparingLong(Item::amountVnd);
~~~

For decimals/money, use matching numeric types and comparators (`BigDecimal::compareTo` where permitted by contract), never casting `long` down to `int` for quick sorting.

### 4.5. Comparators must define a consistent total order

A valid comparator must satisfy properties such as:

- **Antisymmetry of sign:** sign of `compare(a,b)` opposes sign of `compare(b,a)`.
- **Transitivity:** if `a < b` and `b < c`, then `a < c`.
- **Consistency over fixed data:** the same pair returns the same outcome throughout a sort pass.

A comparator reading mutable global state or using `Random` to break ties can produce nondeterministic results or even cause sorting algorithms to fail.

### 4.6. Stable sort does not replace a tie-breaker

On an **ordered Stream**, `sorted()` is guaranteed **stable**: elements considered equal by the comparator retain their original encounter order. On an **unordered Stream**, no such stability guarantee applies.

If encounter order from a distributed source is unstable, stable sorting merely preserves an **unguaranteed input order**. For reproducible top-K reports, include a tie-breaker that distinguishes elements (ID/sequence per contract).

### 4.7. Nulls and comparators

If the source contains null elements:

~~~java
List<String> words = new ArrayList<>(
    Arrays.asList("B", null, "A"));

List<String> ordered = words.stream()
    .sorted(Comparator.nullsLast(
        Comparator.naturalOrder()))
    .toList();
// [A, B, null]
~~~

`List.of("A", null)` is invalid; here `Arrays.asList` intentionally constructs a source with null. In business pipelines, decide whether **null means missing, invalid, or sortable**, rather than silently pushing nulls to the end.

## 5. `distinct()`: what does it deduplicate?

Practical definition: `distinct()` returns elements **distinct according to `equals`**. It knows nothing about `eventId`, `orderId`, `transactionId`, source offset, or latest-version retention policies unless those fields are represented appropriately in the element's value semantics.

### 5.1. With basic types

~~~java
List<String> tags = Stream.of(
        "core", "mobile", "core", "retail", "mobile")
    .distinct()
    .toList();
// [core, mobile, retail] because the source is ordered.
~~~

The input is `String`; `String.equals` compares contents. On an ordered Stream, `distinct` retains the **first** occurrence in each equivalence class.

### 5.2. With `record`

~~~java
record Event(String id, String sku, long amount, int version) {}

List<Event> events = Stream.of(
        new Event("E-01", "PEN", 100L, 1),
        new Event("E-01", "PEN", 100L, 1),
        new Event("E-01", "PEN", 120L, 2))
    .distinct()
    .toList();

// Remaining two elements:
// Event(E-01,PEN,100,version1)
// Event(E-01,PEN,120,version2)
~~~

Two `Event` records matching across all four fields are considered equal. However, version 2 differs from version 1 so both remain. That is **right per Java equality**, yet not a "keep only the latest update" policy.

### 5.3. Same event, different source position

~~~java
record Delivery(
    String partition, long offset, Event event
) {}

Delivery first = new Delivery(
    "P0", 0L, new Event("E-01", "PEN", 100L, 1));

Delivery replay = new Delivery(
    "P1", 7L, new Event("E-01", "PEN", 100L, 1));

long deliveryCount = Stream.of(first, replay)
    .distinct()
    .count(); // 2

long eventPayloadCount = Stream.of(first, replay)
    .map(Delivery::event)
    .distinct()
    .count(); // 1
~~~

`Delivery` differs in `partition/offset`, so the two deliveries remain distinct. Only after **mapping to the Event payload** do they compare equal.

Do not modify `Delivery.equals` to ignore source position just to make `.distinct()` return one item; source positions remain needed for **coverage, replay, and audit**. Changing the **data level before deduplicating** is far clearer.

### 5.4. `distinct()` is not dedup by key

~~~java
record Product(String sku, int version, long price) {}

List<Product> rows = List.of(
    new Product("PEN", 1, 100L),
    new Product("PEN", 2, 120L),
    new Product("BOOK", 1, 300L));
~~~

`rows.stream().distinct()` returns **all three**, because the two PEN records differ in `version/price`. If business requires the **highest version of each SKU**, add **group + max-version selection + conflict validation** logic rather than relying solely on `distinct()`.

### 5.5. Do not use `TreeSet` with a tie-less comparator for dedup

~~~java
record Sale(String id, long amount) {}
Comparator<Sale> onlyAmount =
    Comparator.comparingLong(Sale::amount);

Set<Sale> set = Stream.of(
        new Sale("A", 100),
        new Sale("B", 100))
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(onlyAmount)));

// Only one element may remain:
// the comparator treats A and B as equal position (compare==0).
~~~

`TreeSet` determines distinctness via its **comparator**, whereas `Stream.distinct()` uses **equals**. When a comparator checks only amount, two sales with different IDs yet equal amounts get collapsed by the `TreeSet`.

To retain both transactions:

~~~java
Comparator<Sale> amountThenId =
    Comparator.comparingLong(Sale::amount)
        .thenComparing(Sale::id);
~~~

Even then, **never use `TreeSet` alone as a business dedup store** when unresolved versions/conflicts exist. Keep identity, comparison, and update policies separate.

### 5.6. Equality and hashes must be stable

For mutable classes whose `equals/hashCode` inspect mutable fields, hashing/dedup can break. A `record` holding a mutable `List` is only **shallowly immutable**; defend with `List.copyOf` or immutable types when consistency matters.

Inside a pipeline:

- Never mutate fields used by `equals/hashCode` during `distinct`.
- Never mutate the source collection during traversal.
- Never use an external counter variable inside a lambda to simulate `distinctByKey`.
- Never use `System.identityHashCode` as a business ID.

### 5.7. Dedup with `Map`/collector and duplicate policies

When data only has events sharing an ID with identical content:

~~~java
Map<String, Event> byId = events.stream()
    .collect(Collectors.toMap(
        Event::id,
        e -> e,
        (a, b) -> {
            if (!a.equals(b)) {
                throw new IllegalStateException(
                    "DUPLICATE_ID_CONFLICT");
            }
            return a;
        },
        TreeMap::new));
~~~

Here `events` has type `List<Event>` from the prior example. If the list contains **version 1 and version 2** for the same ID, this collector will **throw a conflict**, because its contract demands identical payloads per ID.

To pick the latest version, use a **different merge policy**, check **same-version differing payloads**, and define stale-version handling. Never write `(oldValue,newValue)->newValue` unless arrival order equals version order.

## 6. How do exact duplicates, new versions, and conflicts differ?

A DATA_PROCESSING system often has multiple identity levels:

| Field | Scope and role | Example |
| --- | --- | --- |
| `sourcePartition+offset` | Log **delivery** position for replay/checkpoint | P0/12 |
| `eventId` | Logical event identifier in source namespace | O-03 |
| `entityVersion` | Update revision of an entity | O-03/v2 |
| `payload`/`digest` | Update content | SKU=BOOK, amount=160 |
| `businessKey` | Business grouping/query key | BOOK |
| `reportVersion` | Final published version | sales-run/v4 |

**Do not use offsets to conclude two logical events differ**: the same event can be delivered across two partitions. Conversely, **do not use event ID alone to wipe out versions** when the source emits legitimate updates.

### 6.1. Four cases to distinguish

~~~text
O-03 / v1 / BOOK / 150
O-03 / v1 / BOOK / 150  → exact duplicate
O-03 / v2 / BOOK / 160  → valid if version increases
O-03 / v2 / BOOK / 170  → CONFLICT with v2=160
~~~

A batch contract might choose:

1. Normalize/validate payload and version.
2. Group by `eventId`.
3. Drop exact duplicates in each group **by full versioned payload**.
4. If the same ID/version has two different payloads, **quarantine or fail** the entire ID.
5. Without conflict, pick the highest version as **canonical**.
6. Treat older versions as **superseded**, never summing them alongside the newer version.

This is a **latest-state snapshot per entity** policy, not the default rule for every log. If events are **independent additive transactions** rather than updates, retain every unique event ID rather than replacing them with "highest version."

### 6.2. Why isn't `sorted(version).distinct()` enough?

`distinct()` still checks object equality. Even with:

~~~java
events.stream()
    .sorted(Comparator.comparingInt(Event::version).reversed())
    .distinct()
    .toList();
~~~

both v1 and v2 remain because their `version` fields differ. **Sorting does not change the definition of equality.**

### 6.3. Why is `firstWins` via a mutable Set inside `filter` risky?

Common pattern:

~~~java
Set<String> seen = new HashSet<>();
List<Event> onePerId = events.stream()
    .filter(e -> seen.add(e.id()))
    .toList();
~~~

This is a predicate **with external mutable state**. On a sequential Stream in a simple batch it may look fine, yet:

- **Depends on encounter order:** an earlier-arriving v1 can block v2.
- Unsafe if `HashSet` is accessed concurrently by a parallel stream.
- Switching to `.parallel()` makes selection nondeterministic even with a concurrent set.
- Fails to distinguish exact duplicates from conflicts.
- Has no checkpoint/replay durability if `seen` only lives in RAM.

If business requires first-wins, **define a sort key and stable tie-breaker** first, then use keyed state/collectors with explicit rules; never rely on accidental side effects inside `filter`.

### 6.4. Handling same-version conflicts

~~~text
O-06/v1/PEN/200
O-06/v1/PEN/210
~~~

There is insufficient evidence to pick which is right. A fail-closed policy can **quarantine the entire O-06 group**, record the conflict in audit, and exclude **both 200 and 210** from report totals.

Other policies might use source priority, signed versions, transaction commit positions, or an authoritative store to resolve, yet must be **specified upfront**. Never pick the later arrival, higher amount, or larger offset just for coding convenience.

### 6.5. Snapshots vs incremental updates

In **batch**, versions can be collected and the latest snapshot chosen. In **stateful streaming**, when O-03 updates from 150 to 160:

\[
AggregateNew=AggregateOld-150+160
\]

if the old record was already summed. Running `.distinct()` or `.sorted()` over a new chunk alone does not perform **retraction/state update** for prior chunks. Streaming requires keyed state and version-aware idempotency/ordering; checkpoints must align with source progress and state.

## 7. `limit(n)`: limiting elements after preceding steps

`limit(n)` is a **short-circuiting stateful intermediate operation**: output contains **at most the first n elements** of the upstream Stream (when encounter order exists). `n` must be **non-negative**.

~~~java
List<Integer> firstTwo = Stream.of(7, 3, 9, 1)
    .limit(2)
    .toList();
// [7, 3]

List<Integer> none = Stream.of(7, 3, 9)
    .limit(0)
    .toList();
// []
~~~

`limit(-1)` throws `IllegalArgumentException`.

### 7.1. `limit` after `filter`

~~~java
List<Integer> evens = Stream.of(1, 2, 3, 4, 5, 6)
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList();
// [2, 4]
~~~

This means **the first two matching elements**, not "check the first two elements and keep evens." Swapping them:

~~~java
List<Integer> early = Stream.of(1, 2, 3, 4, 5, 6)
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList();
// [2]
~~~

### 7.2. `limit` after `sorted`

~~~java
List<Integer> top3 = Stream.of(10, 50, 20, 40, 30)
    .sorted(Comparator.reverseOrder())
    .limit(3)
    .toList();
// [50, 40, 30]
~~~

This is **whole-set top 3** by comparator. To determine the three largest values, `sorted` normally still has to inspect the rest of the finite dataset; putting `limit` after sort **does not guarantee** the algorithm holds only three items in RAM.

### 7.3. `limit` before `sorted` is not global top-K

~~~java
List<Integer> first3Sorted = Stream.of(
        10, 50, 20, 40, 30)
    .limit(3)
    .sorted(Comparator.reverseOrder())
    .toList();
// [50, 20, 10], missing 40 and 30.
~~~

Reordering operators changes the **population being ranked**, not merely performance.

### 7.4. Limiting output differs from limiting source reads

A pipeline:

~~~java
input.stream()
    .filter(complexPredicate)
    .limit(10)
    .toList();
~~~

returns at most 10 elements, yet may have to **read very many source records** to find 10 matching ones. When the source is file/DB/network, I/O cost does not equal output element count.

If the source has **no matching records**, the terminal may traverse to the very end to return an empty list.

### 7.5. Limit is not an error-handling policy

A design flaw:

~~~java
input.stream()
    .filter(this::valid)
    .limit(100)
    .toList();
~~~

and marking the job "batch fully processed." The pipeline only produced 100 selected records; **remaining elements may never have been inspected or classified**. If a batch is obligated to reconcile all inputs, track progress/manifests and classify the entire source **independently of display limits**.

In DATA_PROCESSING, **top-K/report limit is not a source progress/checkpoint boundary**.

## 8. `skip(n)` and stable pagination

`skip(n)` discards **the first n elements** of the upstream Stream; on an ordered stream, that is the prefix. `n` must be non-negative.

~~~java
List<Integer> page = IntStream.rangeClosed(1, 10)
    .boxed()
    .skip(3)
    .limit(4)
    .toList();
// [4, 5, 6, 7]
~~~

### 8.1. Pagination requires a deterministic sort key

For page 2 of size 3:

~~~java
List<Order> page2 = orders.stream()
    .sorted(byAmountDescThenId)
    .skip(3)
    .limit(3)
    .toList();
~~~

Here `orders` is the validated/deduped/canonical set, and `byAmountDescThenId` has an explicit tie-breaker. If `orders` is a `HashSet` and the comparator leaves ties unresolved, pages can **shift elements across calls**.

### 8.2. Sorting, paging, and source mutation

Even with a good comparator, offset pagination becomes unstable if the source mutates between reads:

~~~text
Page 1 read: [A(100), B(90), C(80)]
Then X(110) is inserted.
Page 2 read via skip(3) on new source:
                [C(80), D(70), E(60)]
~~~

Page 2 repeats C from Page 1. For stable pagination over changing data, consider:

- A fixed **snapshot/version** across all pages.
- Cursor/keyset pagination using the **full sort key and ID**.
- Update/backfill contracts for newly arriving data.

`skip` on an in-JVM Stream does not replace durable pagination protocols at the DB/broker layer.

### 8.3. Large offsets incur cost

~~~java
List<Order> farPage = orders.stream()
    .sorted(byAmountDescThenId)
    .skip(1_000_000)
    .limit(50)
    .toList();
~~~

Do not assume the pipeline processes only 50 records. It may have to **sort** a huge dataset and discard one million items. For multi-million-row datasets, use indexes/keyset pagination or a pre-ordered database source.

### 8.4. `skip` does not eliminate the duty to classify the source

If 10,000 events must be audited, calling `.skip(100).limit(100)` to display page 2 does not prove the remaining 9,800 events were validated, deduplicated, or routed to side outputs. **Result pagination** and **complete input processing** are separate responsibilities.

## 9. Reordering operators: same names, different results

### 9.1. `distinct → limit` vs `limit → distinct`

~~~java
List<String> input = List.of("A", "A", "B", "C", "D");

List<String> correct = input.stream()
    .distinct()
    .limit(3)
    .toList();
// [A, B, C]

List<String> different = input.stream()
    .limit(3)
    .distinct()
    .toList();
// [A, B]
~~~

To get **the first three distinct values**, deduplicate **before** applying `limit`. Limiting first inspects three deliveries that contain only two distinct values.

### 9.2. `sorted → distinct` vs `distinct → sorted`

With pure operations, stable equality, and a valid comparator, sorting and deduplicating generally yield **the same set of distinct equivalence classes**; however, which representative is kept can depend on encounter order and comparator when objects compare `equals`.

In terms of resources, when many exact duplicates exist, `distinct → sorted` can shrink the set to sort. Yet it must keep a set of seen values; never reorder mechanically when adjacent operations have side effects or business-identity conflicts exist.

~~~java
List<Integer> values = List.of(9, 3, 9, 1, 3);

List<Integer> a = values.stream()
    .distinct().sorted().toList(); // [1,3,9]

List<Integer> b = values.stream()
    .sorted().distinct().toList(); // [1,3,9]
~~~

The sample outputs match because elements are Integers, the comparator aligns with equality, and there is no complex business state. Never assume every operator permutation is equivalent.

### 9.3. `filter → limit` vs `limit → filter`

~~~java
List<Integer> input = List.of(1, 2, 3, 4, 5, 6);

List<Integer> firstTwoEven = input.stream()
    .filter(n -> n % 2 == 0)
    .limit(2)
    .toList(); // [2,4]

List<Integer> evenOfFirstTwo = input.stream()
    .limit(2)
    .filter(n -> n % 2 == 0)
    .toList(); // [2]
~~~

One asks "first two valid records"; the other asks "among the first two records, how many are valid?" **Not an equivalent optimization.**

### 9.4. `sorted → limit` vs `limit → sorted`

~~~java
List<Integer> input = List.of(10, 80, 20, 90, 30);

List<Integer> globalTop2 = input.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList(); // [90,80]

List<Integer> prefixTop2 = input.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList(); // [80,10]
~~~

This counterexample suffices to show **global top-K** and **prefix top-K** differ. For genuine batch top-K, first establish **canonical set and sort key**, then limit.

### 9.5. `takeWhile` and `dropWhile` do not replace `filter`/`skip`

~~~java
List<Integer> input = List.of(2, 4, 7, 6, 8);

List<Integer> prefixEven = input.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList(); // [2,4]

List<Integer> allEven = input.stream()
    .filter(n -> n % 2 == 0)
    .toList(); // [2,4,6,8]

List<Integer> afterPrefix = input.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList(); // [7,6,8]
~~~

On ordered Streams, `takeWhile`/`dropWhile` act on a **contiguous prefix**. They do not replace `filter` for dropping all matching elements across the whole stream. On unordered Streams, never interpret prefix semantics using an order the source does not guarantee.

### 9.6. Quick decision table

| Goal | Semantically right pipeline |
| --- | --- |
| Three largest numbers in entire batch | `sorted(desc).limit(3)` |
| First three elements sorted descending | `limit(3).sorted(desc)` |
| First three **distinct** values by encounter order | `distinct().limit(3)` |
| Distinct values within first three elements | `limit(3).distinct()` |
| First two ACCEPT events | `filter(ACCEPT).limit(2)` |
| ACCEPT events within first two events | `limit(2).filter(ACCEPT)` |
| Stable ranked pagination | `sorted(totalOrder).skip(n).limit(pageSize)` on frozen snapshot |
| Latest version per ID | Group/validate by ID+version then `max(version)`; **never just `distinct()`** |
| Top 2 **per SKU** | Group by SKU, then sort+limit inside **each group** |

## 10. Practice Dataset: 15 deliveries, multiple scenarios

We construct a finite batch with **two partitions** and a versioned update model:

~~~text
Delivery(
    partition, offset,
    Event(orderId, sku, amountVnd, version)
)
~~~

`Event` represents **a state snapshot of an order at a version**, not an independent `ADD amount` command. For the same order ID, a higher-version record **replaces** the older one.

### 10.1. Processing contract

1. Each partition has contiguous offsets **0..N-1** in the demo dataset; cursor is `nextOffset` per partition. Brokers with log compaction or gaps need a different connector contract.
2. `orderId` non-blank; `sku` in `{BOOK,PEN}`; `amountVnd > 0`; `version >= 1`.
3. **Exact duplicate:** identical `Event` across all four fields including version, even at different source positions → count only one unique payload.
4. **Superseded:** same `orderId` with lower version than newest, without conflict → exclude old versions from final snapshot.
5. **Conflict:** same `orderId` and **same version** with differing payload → **quarantine the entire order ID**, never pick one arbitrarily.
6. **Invalid:** invalid records are counted and quarantined in the batch, excluded from snapshot.
7. After canonicalization: sort by `amountVnd DESC`, tie-breaker `orderId ASC`.
8. `top3` selects the first three orders of the full canonical set. Sample page `skip(2).limit(3)` takes **three orders starting at index 2** of the ranking.
9. Reconcile all **15 deliveries**, classification branches, canonical order count, per-SKU totals, and top lists.
10. This lesson only demonstrates an in-memory batch snapshot. **Never ACK brokers or publish to real sinks** without checkpoints/idempotency/quality contracts.

### 10.2. Source by partition

| Partition | Offset | Order ID | SKU | Amount VND | Version | Interpretation |
| --- | ---: | --- | --- | ---: | ---: | --- |
| P0 | 0 | O-01 | BOOK | 100 | 1 | Unique |
| P0 | 1 | O-03 | BOOK | 150 | 1 | Will be superseded by v2 |
| P0 | 2 | O-04 | PEN | 120 | 1 | Unique |
| P0 | 3 | O-02 | PEN | 90 | 2 | Newer version |
| P0 | 4 | O-07 | BOOK | 40 | 1 | Unique |
| P0 | 5 | O-04 | PEN | 120 | 1 | Exact duplicate |
| P0 | 6 | O-03 | BOOK | 160 | 2 | Supersedes v1 |
| P0 | 7 | O-10 | PEN | 70 | 1 | Unique |
| P1 | 0 | O-02 | PEN | 80 | 1 | Will be superseded by v2 |
| P1 | 1 | O-01 | BOOK | 100 | 1 | Cross-partition exact duplicate |
| P1 | 2 | O-05 | BOOK | 120 | 1 | Unique |
| P1 | 3 | O-06 | PEN | 200 | 1 | Same ID/version, different payload |
| P1 | 4 | O-08 | PEN | 0 | 1 | Invalid |
| P1 | 5 | O-09 | BOOK | 90 | 1 | Unique |
| P1 | 6 | O-06 | PEN | 210 | 1 | Conflicts with O-06/v1=200 |

Ordering **within each partition** is checked for `nextOffset`; interleaving between P0/P1 reads must never serve as business priority.

### 10.3. Semantic branching

**15 deliveries = 1 invalid + 2 exact duplicates + 2 superseded + 2 in conflict group + 8 canonical**

Note: **both** deliveries of O-06 count into the conflict branch, so **conflicted deliveries = 2** while **conflicted order IDs = 1**. Never count the conflict only once when reconciling delivery counts.

Canonical orders:

| Order | SKU | Amount | Version | Reason retained |
| --- | --- | ---: | ---: | --- |
| O-01 | BOOK | 100 | 1 | Two identical deliveries, 1 payload kept |
| O-02 | PEN | 90 | 2 | Replaces O-02/v1=80 |
| O-03 | BOOK | 160 | 2 | Replaces O-03/v1=150 |
| O-04 | PEN | 120 | 1 | Two identical deliveries, 1 payload kept |
| O-05 | BOOK | 120 | 1 | Unique |
| O-07 | BOOK | 40 | 1 | Unique |
| O-09 | BOOK | 90 | 1 | Unique |
| O-10 | PEN | 70 | 1 | Unique |

O-06 **is excluded from totals** due to same-version conflict; O-08 is invalid.

### 10.4. Hand-computed oracle

\[
N_{\mathrm{received}}=
15=
1_{\mathrm{invalid}}+
2_{\mathrm{exactDup}}+
2_{\mathrm{superseded}}+
2_{\mathrm{conflictedDelivery}}+
8_{\mathrm{canonical}}
\]

\[
BOOK=100+160+120+40+90=510\ \mathrm{VND}
\]

\[
PEN=90+120+70=280\ \mathrm{VND}
\]

\[
GrandTotal=510+280=790\ \mathrm{VND}
\]

**Full ranking of all 8 canonical orders:**

| Rank | Order ID | Amount VND | SKU |
| ---: | --- | ---: | --- |
| 1 | O-03 | 160 | BOOK |
| 2 | O-04 | 120 | PEN |
| 3 | O-05 | 120 | BOOK |
| 4 | O-01 | 100 | BOOK |
| 5 | O-02 | 90 | PEN |
| 6 | O-09 | 90 | BOOK |
| 7 | O-10 | 70 | PEN |
| 8 | O-07 | 40 | BOOK |

Ties at 120 and 90 are broken by **ascending ID**. Results:

- `top3 = [O-03:160, O-04:120, O-05:120]`.
- `pageSkip2Limit3 = [O-05:120, O-01:100, O-02:90]`.
- `top2BySku.BOOK = [O-03:160, O-05:120]`.
- `top2BySku.PEN = [O-04:120, O-02:90]`.

These results serve as the oracle to verify the Java 17 program; never check only **grandTotal=790** while ignoring ordering, versions, and conflicts.

## 11. Java 17: canonicalization, sorting, deduplication, and limiting pipeline

The following self-contained example performs:

1. Verifies the manifest **per partition** so source delivery processing is not confused with output limits.
2. Splits `VALID/INVALID` via pure predicate.
3. Groups by `orderId` then `map(Delivery::event).distinct()` to eliminate **exact payload duplicates**.
4. Checks **same-ID/same-version payload conflicts**.
5. For conflict-free IDs, picks the newest via `max(version)`; older versions are counted as **superseded**, excluded from final snapshot.
6. Uses `sorted` with descending amount and ascending ID comparator; `limit(3)` selects global top 3.
7. `skip(2).limit(3)` over the **same ranked canonical set** to extract a page.
8. `groupingBy` then sort/limit **inside each SKU** for top 2 per SKU.
9. `reduce(Math::addExact)` for sums and reconciles **every branch + every SKU**.
10. Marks **do not publish as final** when unresolved conflicts exist; ranked results serve only to demonstrate/reconcile the non-conflicting canonical set.

### 11.1. Complete source code

Save as **`SortedDistinctLimitDemo.java`** and run with JDK 17 or newer:

~~~java
import java.util.*;
import java.util.stream.*;

public class SortedDistinctLimitDemo {
    record Event(
        String orderId,
        String sku,
        long amountVnd,
        int version
    ) {}

    record Delivery(
        String partition,
        int offset,
        Event event
    ) {}

    static final Comparator<Event> RANKING =
        Comparator.comparingLong(Event::amountVnd)
            .reversed()
            .thenComparing(Event::orderId);

    static boolean valid(Event e) {
        return e != null
            && e.orderId() != null
            && !e.orderId().isBlank()
            && e.sku() != null
            && Set.of("BOOK", "PEN").contains(e.sku())
            && e.amountVnd() > 0L
            && e.version() >= 1;
    }

    static Delivery d(
        String partition,
        int offset,
        String orderId,
        String sku,
        long amount,
        int version
    ) {
        return new Delivery(
            partition, offset,
            new Event(orderId, sku, amount, version));
    }

    static String label(Event e) {
        return e.orderId() + ":" + e.amountVnd();
    }

    static void require(boolean ok, String message) {
        if (!ok) {
            throw new IllegalStateException(message);
        }
    }

    public static void main(String[] args) {
        // Source batch: P0 has 8 deliveries, P1 has 7.
        // Within each partition, offsets are 0..N-1.
        List<Delivery> input = List.of(
            d("P0", 0, "O-01", "BOOK", 100L, 1),
            d("P1", 0, "O-02", "PEN",  80L, 1),
            d("P0", 1, "O-03", "BOOK", 150L, 1),
            d("P1", 1, "O-01", "BOOK", 100L, 1),
            d("P0", 2, "O-04", "PEN",  120L, 1),
            d("P1", 2, "O-05", "BOOK", 120L, 1),
            d("P0", 3, "O-02", "PEN",  90L, 2),
            d("P1", 3, "O-06", "PEN",  200L, 1),
            d("P0", 4, "O-07", "BOOK",  40L, 1),
            d("P1", 4, "O-08", "PEN",   0L, 1),
            d("P0", 5, "O-04", "PEN",  120L, 1),
            d("P1", 5, "O-09", "BOOK",  90L, 1),
            d("P0", 6, "O-03", "BOOK", 160L, 2),
            d("P1", 6, "O-06", "PEN",  210L, 1),
            d("P0", 7, "O-10", "PEN",   70L, 1)
        );

        Map<String, Integer> observedNextOffsets =
            new TreeMap<>(Map.of("P0", 0, "P1", 0));

        // Source coverage: only for mock sources with
        // contiguous offsets; does not auto-ACK a broker.
        for (Delivery delivery : input) {
            Integer expected =
                observedNextOffsets.get(delivery.partition());
            require(expected != null
                    && delivery.offset() == expected,
                "SOURCE_POSITION_GAP");
            observedNextOffsets.put(
                delivery.partition(),
                Math.addExact(expected, 1));
        }
        require(observedNextOffsets.equals(
                Map.of("P0", 8, "P1", 7)),
            "SOURCE_MANIFEST_MISMATCH");

        long received = input.size();

        // distinct(Delivery) does NOT merge deliveries
        // across different partitions/offsets.
        long distinctDeliveries = input.stream()
            .distinct()
            .count();

        // map to Event before distinct: 2
        // exact duplicate payloads are collapsed.
        long distinctPayloads = input.stream()
            .map(Delivery::event)
            .distinct()
            .count();

        // Validate before grouping by orderId.
        List<Delivery> validInput = input.stream()
            .filter(x -> valid(x.event()))
            .toList();
        long invalid = received - validInput.size();

        Map<String, List<Delivery>> byOrderId =
            validInput.stream()
                .collect(Collectors.groupingBy(
                    x -> x.event().orderId(),
                    TreeMap::new,
                    Collectors.toList()));

        List<Event> canonical = new ArrayList<>();
        List<String> conflictedIds = new ArrayList<>();
        long exactDuplicateRows = 0L;
        long superseded = 0L;
        long conflictedUniquePayloads = 0L;

        // Process ID groups in TreeMap order for
        // reconciliation and reproducibility.
        for (Map.Entry<String, List<Delivery>> group
                : byOrderId.entrySet()) {
            List<Delivery> deliveries = group.getValue();

            // Dedup by Event PAYLOAD equality,
            // not by Delivery offset.
            List<Event> uniquePayloads = deliveries.stream()
                .map(Delivery::event)
                .distinct()
                .toList();

            exactDuplicateRows = Math.addExact(
                exactDuplicateRows,
                (long) deliveries.size()
                    - uniquePayloads.size());

            // If same version has different payloads:
            // QUARANTINE the entire orderId.
            Map<Integer, List<Event>> byVersion =
                uniquePayloads.stream()
                    .collect(Collectors.groupingBy(
                        Event::version));

            boolean hasConflict = byVersion.values().stream()
                .anyMatch(v -> v.size() > 1);

            if (hasConflict) {
                conflictedIds.add(group.getKey());
                // Count the group's unique payloads into
                // the conflict branch without double-counting
                // exact duplicates already counted above.
                conflictedUniquePayloads = Math.addExact(
                    conflictedUniquePayloads,
                    uniquePayloads.size());
                continue;
            }

            Event newest = uniquePayloads.stream()
                .max(Comparator.comparingInt(
                    Event::version))
                .orElseThrow();

            superseded = Math.addExact(
                superseded, uniquePayloads.size() - 1L);
            canonical.add(newest);
        }

        // Total order: amount DESC, ID ASC.
        List<Event> ranking = canonical.stream()
            .sorted(RANKING)
            .toList();

        List<String> top3 = ranking.stream()
            .limit(3)
            .map(SortedDistinctLimitDemo::label)
            .toList();

        List<String> pageSkip2Limit3 = ranking.stream()
            .skip(2)
            .limit(3)
            .map(SortedDistinctLimitDemo::label)
            .toList();

        List<String> allRanking = ranking.stream()
            .map(SortedDistinctLimitDemo::label)
            .toList();

        // Top 2 within EACH SKU, not top 2
        // of the entire canonical set.
        Map<String, List<String>> top2BySku =
            canonical.stream()
                .collect(Collectors.groupingBy(
                    Event::sku,
                    TreeMap::new,
                    Collectors.collectingAndThen(
                        Collectors.toList(),
                        group -> group.stream()
                            .sorted(RANKING)
                            .limit(2)
                            .map(SortedDistinctLimitDemo::label)
                            .toList())));

        Map<String, Long> amountBySku =
            canonical.stream()
                .collect(Collectors.groupingBy(
                    Event::sku,
                    TreeMap::new,
                    Collectors.reducing(
                        0L,
                        Event::amountVnd,
                        Math::addExact)));

        long grandTotal = canonical.stream()
            .mapToLong(Event::amountVnd)
            .reduce(0L, Math::addExact);

        long sumBySku = amountBySku.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);

        // COUNT INVARIANT: every delivery belongs to
        // exactly one branch per demo contract.
        long classified = Math.addExact(
            Math.addExact(invalid, exactDuplicateRows),
            Math.addExact(
                Math.addExact(
                    superseded, conflictedUniquePayloads),
                canonical.size()));

        require(received == 15L
                && validInput.size() == 14
                && invalid == 1L
                && distinctDeliveries == 15L
                && distinctPayloads == 13L
                && exactDuplicateRows == 2L
                && superseded == 2L
                && conflictedUniquePayloads == 2L
                && conflictedIds.equals(List.of("O-06"))
                && canonical.size() == 8
                && classified == received,
            "CLASSIFICATION_RECONCILIATION_FAILED");

        require(
            amountBySku.equals(
                Map.of("BOOK", 510L, "PEN", 280L))
                && sumBySku == grandTotal
                && grandTotal == 790L,
            "AMOUNT_RECONCILIATION_FAILED");

        require(top3.equals(List.of(
                "O-03:160", "O-04:120", "O-05:120"))
                && pageSkip2Limit3.equals(List.of(
                    "O-05:120", "O-01:100", "O-02:90"))
                && top2BySku.equals(Map.of(
                    "BOOK", List.of(
                        "O-03:160", "O-05:120"),
                    "PEN", List.of(
                        "O-04:120", "O-02:90")))
                && allRanking.equals(List.of(
                    "O-03:160", "O-04:120",
                    "O-05:120", "O-01:100",
                    "O-02:90", "O-09:90",
                    "O-10:70", "O-07:40")),
            "RANKING_RECONCILIATION_FAILED");

        // Full source and valid aggregates do NOT
        // mean final publication is allowed:
        // O-06 still has an unresolved conflict.
        require(!conflictedIds.isEmpty(),
            "EXPECTED_CONFLICT_MISSING");

        System.out.println("nextOffsets="
            + observedNextOffsets);
        System.out.printf(Locale.ROOT,
            "received=%d valid=%d invalid=%d"
                + " exactDuplicates=%d superseded=%d"
                + " conflictedPayloads=%d"
                + " conflictedOrders=%d canonical=%d%n",
            received, validInput.size(), invalid,
            exactDuplicateRows, superseded,
            conflictedUniquePayloads,
            conflictedIds.size(), canonical.size());
        System.out.printf(Locale.ROOT,
            "distinctDeliveries=%d"
                + " distinctPayloads=%d%n",
            distinctDeliveries, distinctPayloads);
        System.out.println("conflictedOrderIds="
            + conflictedIds);
        System.out.println("amountBySku=" + amountBySku);
        System.out.println("grandTotal=" + grandTotal);
        System.out.println("ranking=" + allRanking);
        System.out.println("top3=" + top3);
        System.out.println("pageSkip2Limit3="
            + pageSkip2Limit3);
        System.out.println("top2BySku=" + top2BySku);
        System.out.println(
            "qualityStatus=BLOCKED_PENDING_CONFLICT_RESOLUTION");
        System.out.println("reconciliation=PASS");
    }
}
~~~

### 11.2. Compile and run

~~~bash
javac SortedDistinctLimitDemo.java
java SortedDistinctLimitDemo
~~~

### 11.3. Expected output

~~~text
nextOffsets={P0=8, P1=7}
received=15 valid=14 invalid=1 exactDuplicates=2 superseded=2 conflictedPayloads=2 conflictedOrders=1 canonical=8
distinctDeliveries=15 distinctPayloads=13
conflictedOrderIds=[O-06]
amountBySku={BOOK=510, PEN=280}
grandTotal=790
ranking=[O-03:160, O-04:120, O-05:120, O-01:100, O-02:90, O-09:90, O-10:70, O-07:40]
top3=[O-03:160, O-04:120, O-05:120]
pageSkip2Limit3=[O-05:120, O-01:100, O-02:90]
top2BySku={BOOK=[O-03:160, O-05:120], PEN=[O-04:120, O-02:90]}
qualityStatus=BLOCKED_PENDING_CONFLICT_RESOLUTION
reconciliation=PASS
~~~

### 11.4. Why report `reconciliation=PASS` yet still `BLOCKED`?

Two things must be kept distinct:

- `reconciliation=PASS` in this example means **all 15 deliveries were classified**, and the eight canonical orders and rankings of the **non-conflicting** population match the oracle; the P0/P1 demo manifest is also complete.
- `qualityStatus=BLOCKED_PENDING_CONFLICT_RESOLUTION` means **O-06 has the same ID/version with two different amounts**. If the final report must reflect all potentially valid orders, we do not know whether to record 200 or 210, so **final publication is forbidden**.

Thus `grandTotal=790` is a **verified provisional total for the non-conflicting canonical set**, not approved final revenue for the entire batch.

If a policy allows **audited/approved quarantine exclusion**, the system can emit an appropriate report version, provided it attaches **quality metadata, excluded IDs, reasons, and business sign-off**; never treat dropping O-06 as source truth by itself.

### 11.5. Why not use `orders.distinct().limit(3)`?

In the program:

~~~java
long distinctDeliveries = input.stream()
    .distinct().count(); // 15

long distinctPayloads = input.stream()
    .map(Delivery::event)
    .distinct().count(); // 13
~~~

The two numbers differ because `Delivery` includes source position. And even **13 distinct payloads** is still not the eight canonical orders: those 13 include invalid O-08, two older versions of O-02/O-03, and two conflicting payloads for O-06. You must apply **validation + equality dedup + version/conflict policy** before ranking/limiting.

### 11.6. Grouping + collector does not provide exactly-once by itself

In the in-memory dataset, `groupingBy` and `distinct` compute results per the code. When moving to broker streams:

- Duplicate IDs can arrive **in a future batch**, not in the same List.
- Older versions can arrive late after newer versions.
- A worker can crash after sink write before checkpoint, causing replay.
- Dedup stores need scope, TTL, and durability matching the source's replay horizon.
- Aggregates need **retraction/state updates** when a new version supersedes an old one.
- Sinks publish snapshots/deltas with dedicated versions and idempotency.

The Java Stream API solves **local transformation**, not the entire distributed recovery protocol.

## 12. Global top-K differs from per-group top-K

A request for "top 3" can mean multiple things:

- **Global top 3** across all canonical orders.
- **Top 3 per SKU**, i.e., a three-element list for each SKU.
- **Top 3 per region per day**, keyed by `(region,day)`.
- **Top 3 per event-time window**, requiring window lifecycles and late-event policies.

These problems are **not equivalent**.

### 12.1. Global top 3

~~~java
List<Event> globalTop3 = canonical.stream()
    .sorted(RANKING)
    .limit(3)
    .toList();
~~~

On the dataset:

~~~text
O-03/BOOK/160
O-04/PEN/120
O-05/BOOK/120
~~~

There is **one list** of three orders across the entire canonical population.

### 12.2. Top 2 within each SKU

~~~java
Map<String, List<Event>> bySku = canonical.stream()
    .collect(Collectors.groupingBy(
        Event::sku,
        TreeMap::new,
        Collectors.toList()));

Map<String, List<Event>> top2EachSku =
    bySku.entrySet().stream()
        .collect(Collectors.toMap(
            Map.Entry::getKey,
            entry -> entry.getValue().stream()
                .sorted(RANKING)
                .limit(2)
                .toList(),
            (a, b) -> {
                throw new IllegalStateException(
                    "DUPLICATE_SKU_ENTRY");
            },
            TreeMap::new));
~~~

In this snippet, `Event`, `canonical`, and `RANKING` come from Section 11's demo class; it illustrates an alternative coding style. Output:

~~~text
BOOK -> [O-03:160, O-05:120]
PEN  -> [O-04:120, O-02:90]
~~~

The cap is **2 per SKU**, not 2 across the dataset. With 100,000 SKUs, retaining two items per group can still consume memory scaling with **key count**.

### 12.3. Where `limit` sits determines what it limits

Wrong for top-2 per SKU:

~~~java
canonical.stream()
    .sorted(RANKING)
    .limit(2)
    .collect(Collectors.groupingBy(Event::sku));
~~~

This takes the **two largest orders system-wide** and then groups them. It fails to produce the two largest orders **for every SKU**.

Right:

~~~text
canonical source
   → groupingBy(SKU)
      → sort by comparator inside each group
      → limit(2) inside each group
~~~

### 12.4. Handle empty groups explicitly

`groupingBy` creates keys only for SKUs present in the input. If a valid catalog SKU has zero transactions, the result map will **omit that key**.

For reports requiring the full SKU catalog, decide whether to:

- Backfill empty `[]` groups from the canonical catalog.
- Return `NO_DATA`.
- Omit that group intentionally.

Never assume a missing key in a map equals 0 unless the contract specifies so.

## 13. Top-K without sorting the entire set: bounded heap

`sorted(RANKING).limit(k)` is **concise and easy to verify** for reasonably small sets. However, global sorting of \(n\) elements typically takes \(O(n\log n)\) time and buffers proportional to \(n\).

When **only the K largest elements** are needed, a **min-heap/bounded priority queue** reduces ranking memory to \(O(k)\) and time to \(O(n\log k)\) once data is canonicalized.

### 13.1. Idea: keep the worst retained element at the heap root

Comparator `RANKING` puts **better elements first**:

~~~text
Best: higher amount; tie broken by smaller orderId
Worst: lower amount; tie broken by larger orderId
~~~

To retain top-K, the heap should place the **worst currently retained element** at `peek()` so a better arrival can evict and replace it quickly.

Java's `PriorityQueue` puts the **smallest element per its comparator** at the head. Thus if `RANKING.compare(best,worst)<0`, passing `RANKING.reversed()` places the **worst** at the head.

### 13.2. Java 17: bounded top-K heap

This **replaces only the ranking portion** of Section 11's program, not the validation/dedup/conflict steps:

~~~java
static List<Event> topKHeap(
    Collection<Event> canonical,
    int k
) {
    if (k < 0) {
        throw new IllegalArgumentException(
            "K_MUST_BE_NON_NEGATIVE");
    }
    if (k == 0) {
        return List.of();
    }

    // Heap keeps the worst retained event at the head.
    PriorityQueue<Event> worstFirst =
        new PriorityQueue<>(RANKING.reversed());

    for (Event event : canonical) {
        if (worstFirst.size() < k) {
            worstFirst.add(event);
        } else {
            Event worst = worstFirst.peek();
            if (RANKING.compare(event, worst) < 0) {
                worstFirst.remove();
                worstFirst.add(event);
            }
        }
    }

    // Sort only the remaining K elements by rank.
    return worstFirst.stream()
        .sorted(RANKING)
        .toList();
}
~~~

Place this method inside `SortedDistinctLimitDemo`, where `Event` and `RANKING` are defined. Expected output:

~~~java
List<String> heapTop3 = topKHeap(canonical, 3)
    .stream()
    .map(SortedDistinctLimitDemo::label)
    .toList();

// [O-03:160, O-04:120, O-05:120]
~~~

**Check:** `heapTop3` must match `canonical.stream().sorted(RANKING).limit(3)`. If they differ, check the comparator, eviction condition, and tie-breaker.

### 13.3. What a heap does not solve

A heap reduces memory only for **top-K ranking**. If upstream steps still need to:

- Remember every `eventId/version` to deduplicate a batch.
- Detect conflicts across any version.
- Group all entities to pick the newest.
- Hold pending joins or window state.

then canonicalization memory still scales with **unique keys/versions**. Never claim the end-to-end pipeline uses **O(k) RAM** just because top-K uses a heap.

### 13.4. Ties without an ID tie-breaker

If the comparator inspects only amount, two events at 120 may be picked arbitrarily by the heap when input order changes. At k=3, **who survives on the boundary** can fluctuate.

For deterministic results:

- Use a comparable, distinguishing tie-breaker key.
- Or explicitly define a "include all tied items at boundary" contract, in which case output can exceed **k elements**.
- Never rely on `HashMap` iteration order or thread arrival time as an implicit tie-breaker.

### 13.5. Distributed top-K

If each partition holds independent canonical entities **and** no business ID spans partitions, computing local top-K and merging globally by comparator can work. With a deterministic total-order comparator, items outside local top-K cannot beat the global top-K under proper partitioning.

**However, if exact duplicates, version updates, or conflicts can span partitions**, you must **resolve cross-partition identities** before local rankings have global meaning. If P0 has O-03/v1 and P1 has O-03/v2, merging two local top-Ks could rank both versions as separate orders.

In distributed systems, keyed shuffle/dedup/state by `orderId` or a merged canonical source must normally happen **before final ranking**.

## 14. Costs of `sorted`, `distinct`, `skip`, and `limit`

| Operation | Typical complexity | Primary state/cost | Caveat |
| --- | --- | --- | --- |
| `filter` | O(n) when scanning all | Usually O(1) per element | Does not replace quality/quarantine policy |
| `map` | O(n) when scanning all | Depends on transform | Side effects / overflow |
| `distinct` | Expected O(n) with good hashing | Up to O(u) for u distinct values | High cardinality and equality semantics |
| `sorted` | Usually O(n log n) | Usually O(n) buffer | Unbounded / large heap pressure |
| `limit(k)` on ordered, stateless upstream | Can stop early | Minimal if upstream needs no global state | Says nothing about source coverage |
| `skip(k)` | Must skip first k elements (per semantics) | Can cost traversal/buffering | Deep offsets, ordered parallel |
| `sorted → limit(k)` | May still scan/sort all n | Does not magically shrink to O(k) RAM | Global top-K |
| Heap top-K | O(n log k) | O(k) **for ranking only** | Requires total comparator and prior canonicalization |
| `groupingBy(key)` | Expected O(n) | Scales with group count and downstream | Hot keys / cardinality |

These figures are **general algorithmic analyses**, not benchmarks or guarantees across every JDK/source. Real performance also depends on boxing, comparators, GC, known-size sources, parallel mode, and Stream implementation optimizations.

### 14.1. Why can `sorted` easily OOM on large sources?

Given 10 million events and wanting top-10:

~~~java
source.stream()
    .sorted(RANKING)
    .limit(10)
    .toList();
~~~

looks like it only produces 10 results, yet **to find the global top 10**, `sorted` may have to buffer and compare huge numbers of events. On large data, use a heap, external sort, an indexed DB with `ORDER BY`, or an engine supporting spill/state backends.

### 14.2. Why doesn't `distinct` have fixed memory?

If all n events are unique, `distinct()` may need to retain **n values** to check future elements. On unbounded continuous data, keeping every ID forever is infeasible.

TTLs and Bloom filters reduce memory under different trade-offs, but note:

- Bloom filters have **false positives**, potentially dropping valid new events.
- TTLs shorter than replay horizons allow old duplicates to look new.
- Dedup per window/entity version can permit safe cleanup after FINAL/retention, yet only as part of the contract.

Never put a Bloom filter into monetary/inventory pipelines demanding exactness without an explicit false-positive policy.

### 14.3. Offset pagination vs keyset pagination

`skip(1_000_000).limit(50)` may have to traverse and discard huge numbers of sorted elements. When reading from a database with an index and stable sort key, a keyset cursor:

~~~text
WHERE (amountVnd, orderId) after lastSeenSortKey
ORDER BY amount DESC, orderId ASC
LIMIT 50
~~~

generally avoids deep offset scanning, though you must write **inequality conditions correctly for mixed DESC/ASC orders** and hold a snapshot. The SQL snippet above is **conceptual pseudocode**, not portable syntax across all DBs.

### 14.4. `limit` does not cap runtime if upstream is expensive

~~~java
source.stream()
    .sorted(RANKING)
    .limit(1)
    .findFirst();
~~~

Only one final element is needed, yet `sorted` still needs the extreme element across the whole population. When only **max/min** is needed, terminal `max(RANKING.reversed())` or `min(RANKING)` matching comparator direction avoids full sorting; always check comparator direction to pick the true best.

Since `RANKING` puts **best first** (better compares < 0), `min(RANKING)` returns best:

~~~java
Event best = canonical.stream()
    .min(RANKING)
    .orElseThrow();
// O-03 / BOOK / 160 / v2
~~~

This picks **top 1** without sorting the entire set. If data is too big to materialize, you still need a strategy to read/merge canonical state first.

## 15. Ordered, unordered, and parallel Streams

Switching from `.stream()` to `.parallelStream()` can change work splitting, lambda invocation order, and synchronization costs. Java still upholds **encounter order** guarantees for operations defined on ordered streams, yet **never assume all side effects run in order**.

### 15.1. `sorted` with parallel

~~~java
List<Integer> values = List.of(9, 2, 7, 1, 5);

List<Integer> ordered = values.parallelStream()
    .sorted()
    .toList(); // [1,2,5,7,9]
~~~

With an ordered Stream and valid comparator, `sorted().toList()` output still follows the specified order even as elements run across threads.

However, if a pipeline lambda logs, updates a global counter, or sends HTTP requests:

~~~java
values.parallelStream()
    .map(n -> {
        // Never assume these logs print in ascending n order.
        System.out.println("processing " + n);
        return n;
    })
    .sorted()
    .toList();
~~~

`processing ...` lines are not guaranteed to follow sorted order. Output ordering and **side-effect timing order** are separate concerns.

### 15.2. `distinct` on ordered parallel can be expensive

On an ordered Stream, `distinct()` must preserve the **first-seen** representative per equivalence class. Maintaining that constraint can require buffering/synchronization in parallel.

If elements are treated as an **unordered business set**, sometimes:

~~~java
List<Integer> unique = values.parallelStream()
    .unordered()
    .distinct()
    .toList();
~~~

can lower overhead in some cases. However, **do not rely on result order** here; if deterministic output is required, sort with a comparator at the end.

### 15.3. Parallel `limit` on ordered Streams

~~~java
List<Integer> firstTen = IntStream.range(0, 1_000_000)
    .parallel()
    .limit(10)
    .boxed()
    .toList();
// [0,1,2,3,4,5,6,7,8,9]
~~~

Because `IntStream.range` is ordered, `limit(10)` must keep **the first 10 elements in encounter order**. Maintaining this can incur high coordination cost when parallel tasks process different slices.

Never add `.unordered()` to optimize if the first ten elements **carry business meaning**.

### 15.4. Side effects and stateful predicates

Avoid:

~~~java
Set<String> seenIds = new HashSet<>();

// Unsafe in parallel, and semantically wrong
// when a higher version arrives later.
// input.parallelStream()
//     .filter(d -> seenIds.add(d.event().orderId()))
//     .limit(10)
//     .toList();
~~~

Even replacing `HashSet` with a concurrent set, keeping **whichever thread arrives first** still fails the policy of picking **the highest version and checking conflicts**.

### 15.5. Should the entire demo pipeline be parallelized?

The demo pipeline consists of:

~~~text
validation → groupingBy(ID) → distinct payloads
→ same-version conflict check → max version
→ sorted ranking → limit/topK → report
~~~

Some stages can run in parallel **with proper associativity and grouping keys**, yet you should not turn every `.stream()` into `.parallelStream()` for a 15-record source. Overhead can exceed gains, and altered execution order can expose unintended state dependencies.

If experimenting with parallel:

1. Keep a **sequential oracle** over the same source snapshot.
2. Avoid external mutable shared maps outside collectors.
3. Ensure grouped conflict detection never drops same-version differences.
4. Merge partial counts/totals using associative operators with valid identities and overflow checks.
5. Use a **deterministic total-order comparator** for ranking.
6. Verify equality of canonical content, top-K, per-SKU totals, counts, and source coverage.
7. Benchmark CPU, allocations, GC, and end-to-end latency before deciding.

## 16. Sorting and deduplicating in batch, micro-batch, and streaming

| Context | Sorting and limiting | Duplicates | Boundaries to manage |
| --- | --- | --- | --- |
| **Finite batch** | Global sort/top-K on frozen manifest | Can group all by ID/version | Input snapshot, memory, quality, output commit |
| **Micro-batch** | Per-epoch top-K or cumulative snapshot | Duplicates can span epochs | Epoch source offsets, keyed state, replay |
| **Continuous streaming** | Materialized top-K state by key/window/revision | Needs long-lived dedup state and TTL | Event time, watermarks, late policies, checkpoints |
| **Distributed** | Local sort/top-K then conditional merge | ID/version can span workers | Shuffle/key ownership, fencing, stable comparators |

### 16.1. Batch: sorting is meaningful once the set is frozen

Once the source is normalized and the manifest confirms all partitions:

~~~text
Read all expected partitions
 → Validate & classify
 → Resolve duplicates/versions/conflicts
 → Freeze canonical snapshot
 → sorted(RANKING).limit(3)
 → Verify & versioned publish
~~~

If a partition is missing yet the job runs `sorted().limit(3)`, output may **look plausible** even though the real top elements sat in the unread partition.

Valid per-SKU totals over the **available subset** do not prove **the source set was complete**.

### 16.2. Micro-batch: an epoch's top-K is not all-time top-K

Example:

~~~text
Epoch 41 top-2: [O-A:200, O-B:180]
Epoch 42 top-2: [O-C:250, O-D:220]
~~~

Cumulative snapshot top-2 may be **O-C:250, O-D:220**, yet if version updates/retractions occur, you cannot simply combine two lists and keep K without knowing which IDs were superseded.

A report needing **top-K of current active state** must maintain state of valid orders, evict superseded versions, and apply updates. `sorted().limit(K)` on **just the latest epoch** gives **that epoch's top-K**, not historical global top-K.

### 16.3. Streaming: top-K by event-time window

Suppose window `[10:00,10:05)` allows 2 minutes for late events:

~~~text
W=10:05 → emit rank revision 1 (ON_TIME)
W=10:06 → new late event or valid correction
          can alter ranking; emit revision 2
W=10:07 → FINAL per illustrative policy
~~~

Here:

- `eventTime` determines which window a record belongs to.
- `watermark`/allowed lateness determines when to finalize/re-emit.
- `eventId/version` determines duplicate/update/conflict.
- Ranking `revision` governs sink upsert/retraction.

If the ranking was `[A,B,C]` and a late event X arrives with a larger amount than A, the new output must update to `[X,A,B]` under a **revision**, rather than appending a second independent leaderboard and adding both.

**The Stream API has no built-in watermark/checkpoint/revision semantics** merely because it provides `.sorted()` and `.limit(3)`; those require dedicated frameworks/state/protocols.

### 16.4. Distributed: identity before ranking

P0 has O-03/v1=150; P1 has O-03/v2=160. If two independent workers build local top-3s and a fan-in step merely sorts them, the output could include **both versions of the same order**.

Implementation strategies:

- Partition/shuffle by `orderId` so one owner canonicalizes the entity.
- Use a state store with consistent version/conflict checks.
- Emit **one canonical record** per ID to the ranking step.
- If local top-K is computed before dedup, prove no required candidate is dropped; this typically requires reordering stages or keeping extra state.

**Never infer global correctness from local top-K lists** while business keys remain distributed with updates and cross-partition duplicates.

### 16.5. Repartitioning/rebalance

When keyed state migrates from an old worker to a new one, transfer:

- Latest version per order.
- Active conflict/pending/invalid handling and retained dedup history.
- Window/ranking state and output revisions.
- Source progress/checkpoints and ownership epoch.
- Fencing so stale outputs cannot overwrite newer snapshots.

A local `HashSet` inside an old worker's lambda is not recoverable state in a distributed system.

## 17. Stream API, data sources, and result guarantees

### 17.1. Never use `limit` as a checkpoint boundary

~~~java
List<Event> top10 = source.stream()
    .sorted(RANKING)
    .limit(10)
    .toList();
~~~

10 is the **ranked output count**, not a safe source offset. With millions of inputs, the source must be read and reconciled fully before declaring top-10 as the batch's final result.

In streaming, top-K state can be updated incrementally, yet checkpoints must still bind **source positions, keyed state, dedup, windows, and output revisions** to a consistent cut.

### 17.2. Input duplicates differ from output duplicates

- **Input duplicate:** O-01/v1 delivered twice across P0/P1; retain one canonical payload in calculations.
- **Output duplicate:** Sink receives the same report V1 twice due to a lost ACK; enforce idempotency via `(runId,reportVersion,destination)`.

`Stream.distinct()` in-JVM only enforces equality over **one traversal**, and does not prevent **duplicate report delivery** to a database, object store, or API.

### 17.3. Replay after crash

Suppose a worker finishes top-3, writes to sink, and crashes before ACKing the source:

~~~text
Input can replay from old checkpoint
Top-3 report V1 may already be written to sink
Crash → source replays → recomputes V1
~~~

If the report was published with a **stable upsert/idempotency key**, retrying the exact same V1 and content causes no duplicate effect. If the sink is unkeyed append, the report may be duplicated.

If rules/schemas changed between runs, the same report V1 could yield different payloads; enforce **version/rules compatibility** and conflict checks rather than silently overwriting.

### 17.4. Checkpoints and dedup retention

Some systems retain seen IDs only for a bounded duration. If the source can replay an event older than retention, that event may be treated as new.

Policies must document:

- Scope of event ID and version.
- Replay/lateness horizon affecting outputs.
- When dedup state can safely be evicted.
- Sink idempotency horizon.
- Reconciliation and backfill plans when historical source data requires correction.

For financial or inventory data, never silently drop or duplicate events just to save memory.

### 17.5. Data errors and final publication

In our dataset, O-06 has a same-version conflict. The program classified all 15 deliveries, yet **lacks evidence** whether 200 or 210 is the true amount.

The system must:

1. Keep both conflicting payloads in quarantine/audit per policy.
2. Verify against the authoritative source or business decision.
3. Optionally emit a diagnostic preview **never labeled final**.
4. After resolving the conflict, produce a canonical snapshot and a new/approved **output version**.
5. Publish idempotently, verifying source coverage and sink commit.

**Never silently call `.max(Comparator.comparingLong(amount))` on a conflict group**: that is an unfounded data selection policy.

## 18. Testing Sorting, Deduplication, and Result Limiting

A pipeline completing and printing three lines **does not prove** it selected the right top-3 over the whole dataset. Tests must cover **comparators, equality, versions, conflicts, operator order, source coverage, and memory bounds**.

### 18.1. Minimum functional test matrix

| Test | Input | Expected result |
| --- | --- | --- |
| Empty source | `[]` | Empty ranking, empty top-K, does not claim data present |
| Single element | `[A:10]` | `limit(3)` still returns one element |
| K=0 | `[A:10,B:20]` | Empty list |
| Negative K | `limit(-1)` | `IllegalArgumentException` |
| Equal amounts | `A:100,B:100` | ID A before B per comparator |
| Huge amounts | Near `Long.MAX_VALUE` | Comparator does not subtract and overflow |
| Exact duplicate | Two Events identical in ID, version, payload | Only one unique payload |
| Cross-partition duplicate | Same Event, different offsets | Do not use `Delivery.distinct()` for business dedup |
| New version | `O-03/v1=150`, `v2=160` | Select v2, v1 superseded |
| Same-version conflict | `O-06/v1=200` and `=210` | Quarantine/blocked, never pick arbitrarily |
| Invalid | Non-positive amount | Routed to invalid, excluded from ranking |
| Interleaved partitions | Preserve per-partition prefix validity | Canonical/rank identical |
| Missing partition | P1 incomplete | Manifest/coverage fails |
| `distinct().limit(3)` | `[A,A,B,C]` | `[A,B,C]` |
| `limit(3).distinct()` | `[A,A,B,C]` | `[A,B]` |
| `sorted().limit(2)` | `[10,80,20,90]` | `[90,80]` |
| `limit(2).sorted()` | `[10,80,20,90]` | `[80,10]` |
| Page offset | 8-item ranking, skip2/limit3 | O-05,O-01,O-02 |
| Global vs per-SKU | BOOK/PEN in dataset | Global top-3 differs from per-SKU top-2 |
| Heap vs sorted | Any K from 0 to N+2 | Identical order and top-K contents |
| Parallel mode | Same source snapshot | Business result equals sequential oracle where contract allows |
| Source mutation | `ArrayList` modified during traversal | Design blocks or avoids undefined outcomes |
| Stream reused | Call Stream after terminal | Never design around reuse |
| Sink retry | Publish V1 twice | Idempotency, no extra business effect |

### 18.2. Testing comparators via order axioms

For three elements A, B, C, verify:

~~~java
Comparator<Event> rank = RANKING;

Event a = new Event("A", "BOOK", 120, 1);
Event b = new Event("B", "PEN", 120, 1);
Event c = new Event("C", "PEN", 90, 1);

require(rank.compare(a, b) < 0, "TIE_BREAK_FAILED");
require(rank.compare(b, c) < 0, "AMOUNT_ORDER_FAILED");
require(rank.compare(a, c) < 0, "TRANSITIVITY_FAILED");
~~~

This uses `Event`, `RANKING`, and `require` from the demo class. These are **three sample checks**, not a replacement for property-based tests over diverse inputs.

If amounts can be negative or near bounds, test validation explicitly and avoid `a.amount - b.amount` comparators (`long` subtraction can overflow).

### 18.3. Metamorphic tests

Starting from a conflict-free canonical snapshot:

1. **Permute delivery interleaving between P0/P1** while preserving per-partition sequences and identical payloads/versions: canonical set and ranking must match.
2. **Add an exact duplicate delivery** with a valid new source position: `received` and `exactDuplicates` increase, **grandTotal and ranking stay unchanged**.
3. **Add a newer version of an order**: old version becomes superseded, SKU totals adjust accordingly.
4. **Add a differing same-version payload**: group moves to conflict, quality gate fails closed; never pick the higher value.
5. **Vary K:** `topK` is a prefix of the full ranking without altering relative order of selected elements.
6. **Swap List implementation** preserving encounter order: deterministic comparator and ranking stay unchanged.
7. **Vary worker count** when pipeline is safely implemented: canonical/rank output stays unchanged.

**Never permute version arrival order under first-wins logic** and claim the test succeeded; that is a different contract dependent on encounter order.

### 18.4. Count invariants

On the simulated dataset:

\[
15=
1_{\mathrm{invalid}}+
2_{\mathrm{duplicates}}+
2_{\mathrm{superseded}}+
2_{\mathrm{conflictPayloads}}+
8_{\mathrm{canonical}}
\]

and:

\[
790=510_{\mathrm{BOOK}}+280_{\mathrm{PEN}}
\]

Additionally:

\[
|top3|\le3,\qquad
|pageSkip2Limit3|\le3
\]

**However**, the report can still be wrong if a partition is missing or events in a partition have not arrived yet: these equations prove only **internal consistency over the read subset**, not source completeness.

### 18.5. Independent oracle for top-K

A test can compare against full-set sorting on a small canonical list:

~~~java
List<Event> oracle = new ArrayList<>(canonical);
oracle.sort(RANKING);

List<Event> expectedTop3 = oracle.stream()
    .limit(3).toList();

List<Event> heapTop3 = topKHeap(canonical, 3);

require(heapTop3.equals(expectedTop3),
    "HEAP_TOP_K_DIFFERENT_FROM_SORT");
~~~

This is a test template after adding Section 13's `topKHeap` method to the same class. Run tests across **diverse seeded random datasets**, including many ties and K larger than n, not just the demo dataset.

### 18.6. Testing empty and null sources

`List.of()` creates a valid empty list:

~~~java
List<Integer> empty = List.of();
List<Integer> sorted = empty.stream()
    .sorted().limit(10).toList();
// []
~~~

While `List.of(null)` throws when creating the source, `Stream.of((String)null)` can hold a null element needing a policy. Calling natural-order `.sorted()` with nulls can throw `NullPointerException`; apply validation or `nullsFirst/nullsLast` **per contract**.

### 18.7. Testing unbounded sources

~~~java
List<Integer> firstFive = Stream.iterate(0, n -> n + 1)
    .limit(5)
    .toList(); // [0,1,2,3,4]
~~~

On an unbounded source, `.sorted().limit(5).toList()` **cannot determine the global smallest five this way** without data bounds or specialized algorithms; `sorted` requires a finite set to finish.

Never call global `.distinct()` on an unbounded source and expect bounded memory. That is where windows, TTLs, state backends, pagination/batch boundaries, or streaming-specific algorithms are needed.

## 19. Observing Resources and Results in Running Systems

| Metric / property | Why monitor it |
| --- | --- |
| `input_delivery_count` | Actual deliveries received in manifest |
| `invalid_count` | Format/business validation error count |
| `exact_duplicate_count` | How many deliveries had duplicate payloads |
| `superseded_version_count` | Older versions replaced |
| `conflicted_entity_count` | IDs with same-version conflict |
| `conflicted_payload_count` | Unique payloads currently quarantined |
| `canonical_entity_count` | IDs selected after merge |
| `ranked_result_count` | Elements in canonical set ranked |
| `top_k_requested` / `top_k_returned` | Detect shortfall due to small set or abnormal filter |
| `group_key_cardinality` | Count of SKU/region/entity groups |
| `dedup_state_bytes` | Memory holding fingerprints/IDs |
| `sort_buffer_bytes` | Sorting memory pressure |
| `spill_bytes` (if engine supports) | Volume spilled to disk |
| `ranking_duration_seconds` | Sort/heap/top-K latency |
| `source_partition_lag` | Any unread source data? |
| `checkpoint_age_seconds` | Is state/dedup recovery point recent? |
| `output_revision_skew` | Are sinks showing the same version? |
| `reconciliation_mismatch_total` | Outputs diverging from oracle/manifest |

### 19.1. Do not mix counts from two levels

`received` is **delivery count**, while `canonical` is **distinct business ID count after version/conflict policy**. They differ intentionally.

In the example:

~~~text
received=15
unique valid payloads=12
canonical entities=8
top-K returned=3
~~~

Never compute `top-K returned / received` as a validity ratio, because top-K is a **display limit**, not a source-quality metric. For invalid ratio, use `invalid/received` once scope is clear.

### 19.2. Measure memory rather than guessing from short code

Two one-line pipelines:

~~~java
source.stream().distinct().sorted().toList();
source.stream().sorted().limit(10).toList();
~~~

can both use massive RAM depending on cardinality, source size, and implementation. Measure heap used, allocations, GC, sort duration, unique ID counts, and buffer sizes. Never assume `limit(10)` guarantees the heap holds at most 10 items.

### 19.3. Limit metric labels

Never attach millions of specific `eventId`, `orderId`, email, payload, or partition-offset values as metric labels. Use bounded-cardinality tags like `stage`, `resultType`, `sku`, and `partition`, while storing conflict details in access-controlled audit/quarantine logs.

### 19.4. Operational alerts

- Sudden spike in same-version conflicts.
- Unusual surge in exact duplicates for a source version.
- Sharp drop in canonical size after upgrading validation rules.
- Source checkpoint stalls while ranking job keeps emitting outputs.
- Ranking memory exceeds budget or sort duration spikes.
- Sink writes an older report version after a newer version.
- Window late correction shifts top-K while downstream misses the new revision.

An alert should identify **stage, data population, source snapshot, rules version, and mismatch type**, not merely "Java Stream slow."

## 20. Runbook: wrong top-K, duplicate IDs, or slow ranking

### 20.1. When top-K differs from expected

1. Identify the source snapshot and **exact population being ranked**: raw deliveries, valid records, or canonical entities?
2. Check `filter`, `distinct`, version policy, conflict quarantine, and source coverage.
3. Check whether `limit` appears **before or after** `sorted`, `filter`, and `distinct`.
4. Verify comparator `amount DESC, ID ASC`, especially tied amounts.
5. If source came from `HashSet`/unordered stream, check for accidental dependence on encounter order.
6. Compare the full ranking on a small dataset against a hand-computed oracle, then verify top-K is its **prefix**.
7. If using a heap, compare against the full-sort oracle on the same canonical input.
8. Optimize the algorithm only after proving ranking logic right.

### 20.2. When record counts drop unexpectedly after `distinct`

1. Check **which type** `distinct` runs on: `Delivery`, `Event`, `String tag`, or a mutable DTO.
2. Inspect `equals/hashCode` on that element type.
3. Separate `exactDuplicate` and `sameID/differentVersion` into distinct metrics.
4. Detect same-ID/same-version conflicts; **never** silently pick latest arrival.
5. If using `TreeSet`, check whether the comparator returns `compare(a,b)==0` for two different business IDs.
6. Reconcile counts: `received`, `invalid`, `exactDuplicates`, `superseded`, `conflictedPayloads`, `canonical`.
7. If the source stream spans beyond one batch, check dedup TTL/checkpoints and replay horizon.

### 20.3. When `.sorted().limit(k)` stresses RAM

1. Measure n, unique key count, sort duration, heap, allocations, and GC.
2. Check if `.toList()` accidentally materializes the whole source before sorting.
3. If only top-K is needed, consider a bounded heap and verify O(k) ranking memory.
4. If a full sorted list is required, use external sorting or a backend supporting spill/indexes.
5. For partitioned inputs, consider local top-K **only after canonical identity is guaranteed**.
6. Never drop dedup/conflict validation just to go faster.
7. Ensure `limit` does not bypass source classification/quarantine or completion barriers.

### 20.4. When pagination duplicates or skips items

1. Verify the comparator provides a distinguishing **total ordering key**.
2. Ensure pages read against **the same source snapshot/version**.
3. Ensure `skip`/`limit` run after the exact same validate/dedup/sort pipeline.
4. If underlying data mutates continuously, switch to cursor/keyset pagination.
5. Never use `HashSet` iteration order or wall-clock arrival as a stable ordering.
6. Check what happens when an order changes version/amount between page 1 and page 2 views.

### 20.5. When version conflicts occur

1. Flag the ID/conflict group and store both payloads with provenance.
2. Block final publication if business requires all conflicts resolved.
3. Check the authoritative source, version semantics, and CDC/replay history.
4. If issuing a correction, emit a **state/output revision** per contract.
5. Verify sink upsert/transaction/idempotency so stale retries cannot overwrite newer versions.
6. Reconcile aggregates, rankings, top-K, per-key counts, and quality status.

### 20.6. When switching to parallel Streams

1. Keep a sequential baseline and fixed input snapshot.
2. Never use stateful `filter` for deduplication.
3. Audit ordered requirements and `findAny/limit/skip/distinct`.
4. Verify collector/combiner logic and associativity of merges.
5. Ensure no unsynchronized access to sources/sinks.
6. Benchmark throughput, memory, GC, latency, and error rates thoroughly.

**Stopping and preserving evidence** is always better than emitting a plausible-looking top-K built on broken source state or canonicalization.

## 21. Common Misconceptions

| Misconception | Why it's wrong | Accurate understanding |
| --- | --- | --- |
| "`sorted()` always sorts amounts right." | Strings, numbers, and comparators differ | Parse to numeric types; use business-key comparator |
| "`sorted()` deduplicates automatically." | Sorting only reorders | Dedup requires explicit equality/identity policy |
| "`distinct()` understands `orderId`." | It compares element `equals` | Map to payload level or group by business ID |
| "Two deliveries at different offsets must be two transactions." | One event can replay/span partitions | Offset is delivery position; ID is logical identity |
| "For same ID, always keep first." | Newer versions may arrive | Pick by version/authority and check conflicts |
| "If same-version payloads differ, pick higher amount." | Unfounded data selection | Fail closed / quarantine or apply defined source priority |
| "`distinct` after sort keeps highest version." | Different versions aren't `equals` | Group and `max(version)` after conflict check |
| "`TreeSet` and `Stream.distinct` behave identically." | TreeSet uses comparator; distinct uses equality | Separate comparator order from identity |
| "Comparator `(a,b)->a.amount-b.amount` is safe." | Numeric subtraction can overflow | Use `comparingLong`/`Long.compare` |
| "`reversed().thenComparing(id)` equals `thenComparing(id).reversed()`." | The latter flips the tie-breaker too | Check primary/secondary key directions |
| "Stable sort always makes output deterministic." | Source encounter order may fluctuate | Provide full tie-breaker or frozen snapshot order |
| "`limit(3).sorted()` gives global top 3." | Only sorts first three elements | `sorted().limit(3)` over full canonical set |
| "`distinct().limit(3)` equals `limit(3).distinct()`." | Limits apply to different populations | Clarify three unique vs unique within first three |
| "`takeWhile` is like `filter`." | Prefix vs whole-stream filtering | Choose based on ordered prefix semantics |
| "`skip` works for pagination even as source mutates." | Inserts shift offsets | Use snapshots + total order or keyset cursors |
| "`limit(10)` guarantees reading at most 10 records." | Upstream filter/sort may scan whole source | Distinguish output size from source work |
| "`sorted().limit(10)` uses O(10) RAM." | Sort may buffer most of n | Use bounded heap or external sort if needed |
| "Heap top-K makes the whole pipeline O(K) memory." | Dedup/version state still scales with keys | Budget memory for every stage |
| "`distinct` on infinite streams is memory-safe." | Seen set can grow forever | Bound dedup state/windows/TTL by horizon |
| "`parallelStream` is always faster with identical results." | State/order/overhead and side effects matter | Benchmark, compare oracle, check collector contracts |
| "Per-worker local top-Ks always merge cleanly." | Cross-partition versions/conflicts exist | Canonicalize identity globally first |
| "Right top-K means batch read full source." | Partitions/manifest entries may be missing | Reconcile coverage separately |
| "Once sorted, broker offsets can be ACKed." | Sorting does not track safe source progress | Use checkpoints and source/sink protocols |
| "`reconciliation=PASS` allows final publish." | Unresolved conflicts may remain | Distinguish internal invariants from quality gates |
| "Java Stream is a streaming engine." | Lacks built-in watermarks/checkpoints | Continuous streams need state/recovery/window protocols |

## 22. Self-Practice Scenarios

### 22.1. Two records with equal score, different IDs

~~~text
Event A: score=95
Event B: score=95
Event C: score=90
~~~

**Task:** Return top 2 by descending score, ascending ID. If encounter order is B,A,C, what must top 2 be?

**Hint:** `[A:95, B:95]`. Comparator must include `thenComparing(ID)`, not rely on arrival order.

### 22.2. Limiting before and after distinct

~~~text
input=[A,A,B,C,D]
~~~

**Task:** Compare `distinct().limit(3)` vs `limit(3).distinct()`.

**Hint:** `[A,B,C]` vs `[A,B]`.

### 22.3. Selecting the latest version

~~~text
O1/v1 amount=100
O1/v2 amount=130
O2/v1 amount=120
~~~

**Task:** Build a current-revenue snapshot; should you sum 100+130+120?

**Hint:** No; under an **entity-replacement snapshot** model, select O1/v2=130 and O2/v1=120, total 250. For **delta** events, semantics differ and this rule wouldn't apply.

### 22.4. Same-version conflict

~~~text
O1/v2 amount=130
O1/v2 amount=135
~~~

**Task:** How do you decide which record is right?

**Hint:** You cannot tell from amount or arrival alone; apply an authority/version contract or quarantine/conflict. `sorted(amount).findFirst()` does not validate source truth.

### 22.5. Top-K per SKU

~~~text
BOOK: 100,90,80
PEN : 200,70,50
~~~

**Task:** What are global top 2 and per-SKU top 2?

**Hint:** Global `[PEN:200,BOOK:100]` by score; per SKU `BOOK=[100,90]`, `PEN=[200,70]`. Include an ID tie-breaker if scores tie.

### 22.6. Duplicate item across pages after update

~~~text
Page 1 (size 2): [A:100,B:90]
Then X:110 arrives.
What does Page 2 (skip 2) on the new snapshot contain?
~~~

**Hint:** New ranking `[X:110,A:100,B:90,...]`, so `skip(2)` can repeat B. Use consistent snapshots or keyset cursors.

### 22.7. Local top-K is insufficient

~~~text
P0: O3/v1 amount=150
P1: O3/v2 amount=160
~~~

**Task:** Why can local sort/limit followed by merge fail?

**Hint:** Both rows represent **one entity at two versions**, not two distinct orders. Canonicalize O3 state before global ranking.

### 22.8. 790 VND total yet O-06 still in conflict

**Task:** Should the report be written to the final table and marked SUCCEEDED?

**Hint:** Per demo policy, **no**. 790 VND sums only the **non-conflicting set**; O-06 is unresolved between 200 and 210. Resolve the conflict or obtain an audited exclusion decision before finalizing.

## 23. Self-Check

### Questions

1. Which Stream category do `sorted`, `distinct`, `limit`, and `skip` belong to? What triggers them?
2. Does encounter order imply sorted by amount or event time?
3. When should you use parameterless `sorted()` vs passing a `Comparator`?
4. When amounts tie, why is an ID tie-breaker needed?
5. How does `Comparator.comparingLong(...).reversed().thenComparing(id)` differ from `comparingLong(...).thenComparing(id).reversed()`?
6. Why is a comparator based on `(int)(a.amount-b.amount)` dangerous?
7. Does stable sort make output deterministic when the source is an unordered `HashSet`?
8. What equality criterion does `distinct()` use? Does it deduplicate by `eventId` automatically?
9. Why do `Delivery(partition,offset,event)` and `Event(id,payload)` yield different distinct counts?
10. If `record Event` has version 1 and version 2, does `.distinct()` remove version 1?
11. Why can a `TreeSet` with an amount-only comparator drop two distinct orders with equal amounts?
12. Define exact duplicate, superseded, and same-version conflict in the sample dataset.
13. If the same `orderId/version` has amounts 200 and 210, why not simply pick 210 as larger?
14. Why is an external mutable `HashSet` in `filter(seen::add)` not a safe version-dedup policy?
15. What does `distinct().limit(3)` return on `[A,A,B,C]`? What does `limit(3).distinct()` return?
16. What does `sorted(desc).limit(2)` return on `[10,80,20,90]`? What does `limit(2).sorted(desc)` return?
17. How does `filter(even).limit(2)` on `[1,2,3,4]` differ from `limit(2).filter(even)`?
18. Is `takeWhile` like `filter`? What happens when the predicate fails partway through an ordered Stream?
19. What numbers does `skip(3).limit(4)` on `IntStream.rangeClosed(1,10)` return?
20. When pages are read over two different snapshots, can an order appear on both pages? Why?
21. Does `limit(10)` prove at most 10 input records were read?
22. Why can `sorted().limit(3)` consume O(n) RAM for very large n?
23. When does an O(K) bounded heap save ranking memory? Does it reduce dedup state to O(K)?
24. Should the heap comparator place the **best** or **worst** element at the root to retain top-K efficiently?
25. How do global top 2 and per-SKU top 2 differ?
26. For the 15 deliveries in the demo, what are the exact counts for `invalid`, `exactDuplicates`, `superseded`, `conflictedUniquePayloads`, and `canonical`?
27. Why is distinct `Delivery` count 15 while distinct `Event` payload count is 13?
28. Why isn't O-03/v1=150 summed alongside O-03/v2=160 in the latest snapshot?
29. How does O-06 affect `qualityStatus` and final report eligibility?
30. What are the canonical totals for BOOK, PEN, and grandTotal?
31. List the eight orders in ranking order from the demo.
32. Which orders appear in `top3` and `skip(2).limit(3)` in the demo?
33. Which orders are top 2 per SKU for BOOK and PEN respectively?
34. Why can per-partition local top-K fail to merge into a valid global top-K when versions span partitions?
35. Why can `distinct` on an ordered Stream be costly when run in parallel?
36. Can `unordered().limit(3)` be used to retrieve the first three business events?
37. Does the Java Stream API automatically provide checkpoints, watermarks, and sink replay transactions?
38. Why doesn't a right top-K output for a snapshot prove the source manifest was complete?
39. How does broker replay differ from `distinct()` removing duplicates in a `List`?
40. Name three tests needed before optimizing top-K with a heap or parallel Stream.

### Suggested Answers

1. **Intermediate operations**; terminal operations like `toList`, `collect`, or `count` trigger on-demand traversal.
2. **No.** Encounter order is source order, which need not be sorted by value or event time.
3. Parameterless for `Comparable` types with fitting natural order; a comparator when business keys/order are needed.
4. So tied items sort **deterministically** instead of depending randomly on source/worker order.
5. The first reverses amount then sorts ID ascending; the second reverses both amount and ID.
6. Subtraction can overflow and violate transitivity/sign consistency; use `comparingLong`/`Long.compare`.
7. **No.** Stable sort only preserves relative order of items comparing equal when encounter order exists; unordered sources lack that order.
8. Element `equals` (and corresponding internal hashing), not business event IDs automatically.
9. `Delivery` includes partition/offset; two receipts of the same Event are two distinct Deliveries.
10. **No**, version is a record component so the two Events differ; pick newest per policy.
11. `TreeSet` treats comparator return 0 as the same element, potentially dropping orders with different IDs.
12. Exact duplicate: identical full payload/version; superseded: older version replaced by valid newer one; conflict: same ID/version with different payload.
13. No evidence one is truer; requires authority/contract/quarantine.
14. Depends on encounter order, `HashSet` is not thread-safe, and it misses conflict/version checks.
15. `[A,B,C]` vs `[A,B]`.
16. `[90,80]` vs `[80,10]`.
17. `[2,4]` vs `[2]`.
18. **No**; `takeWhile` takes the contiguous matching prefix, stopping at the first mismatch.
19. `[4,5,6,7]`.
20. Yes. Newly inserted items shift offsets; use a consistent snapshot or keyset cursor.
21. No. Upstream filter/sort may traverse many inputs to emit 10 outputs.
22. Global sort typically buffers most of the input even though only K items are kept at the end.
23. When needing top-K over a large canonical set; heap bounds **ranking memory** to O(K), while dedup/version state can still be O(unique keys).
24. **Worst** at the root so better arrivals can evict it; e.g., `PriorityQueue<>(RANKING.reversed())` when `RANKING` puts best first.
25. Global picks K across **the whole set**; per-SKU picks up to K **within each group**.
26. `invalid=1`, `exactDuplicates=2`, `superseded=2`, `conflictedUniquePayloads=2`, `canonical=8`.
27. Two deliveries have different positions yet equal Event payloads; two exact duplicates reduce 15−2=13 distinct payloads (including invalid).
28. Because events represent **replacing entity snapshots**, not two independent additions; v2 supersedes v1.
29. O-06's same version has 200 and 210, quarantining the group; `BLOCKED_PENDING_CONFLICT_RESOLUTION`, barring final publication until resolved.
30. `BOOK=510`, `PEN=280`, total `790 VND` for non-conflicting canonicals.
31. `O-03,O-04,O-05,O-01,O-02,O-09,O-10,O-07`.
32. Top3: `O-03,O-04,O-05`; skip2/limit3: `O-05,O-01,O-02`.
33. BOOK: `O-03,O-05`; PEN: `O-04,O-02`.
34. An entity's old version may sit on one partition and newer version on another; canonicalize identity/version before ranking.
35. It must preserve the first representative in encounter order, requiring buffering/synchronization.
36. No; it drops ordering guarantees, fitting only when **any three elements** satisfy the contract.
37. **No.** Frameworks/protocols are needed for state, windows, source offsets, checkpoints, and sinks.
38. Partitions/events might be missing; reconcile source coverage and input snapshot separately.
39. Broker replay involves crashes/checkpoints/sinks; `distinct` only handles equality within one traversal without durable history.
40. E.g.: compare against full-sort oracle, test ties/comparators, test versions/conflicts, test heap across varied K, compare parallel vs sequential, and measure memory/throughput.

## 24. Summary and Application Principles

### 24.1. Quick operation selection table

| Business question | Approach | What to verify |
| --- | --- | --- |
| "Sort orders descending by amount?" | `sorted(comparingLong(...).reversed().thenComparing(id))` | Comparator and tie-breaker |
| "Remove duplicate tags in a List?" | `flatMap(tags).distinct()` | Equality and element comparison level |
| "Drop duplicate deliveries with same payload?" | `map(Delivery::event).distinct()` | Do not confuse offset with event ID |
| "Keep the latest update?" | Group by ID, check conflicts, `max(version)` | Version semantics and quarantine |
| "Get batch-wide top 10?" | Canonical → `sorted(rank).limit(10)` | Complete source, total ranking order |
| "Get page two?" | Snapshot → `sorted(totalOrder).skip(n).limit(k)` | Stable snapshot/cursor |
| "Top K per group?" | `groupingBy` + per-group sort/limit | Do not confuse with global limit |
| "Low-RAM top K?" | Bounded heap after canonicalization | K, comparator, oracle, state memory |
| "Real-time top K?" | Keyed/window state + revisions | Late events, updates, watermarks |
| "Safe replay after crash?" | Checkpoints + dedup + sink idempotency | Safe source progress and output versions |

### 24.2. Checklist before publishing rankings

1. **Is the source complete and stable?** Source snapshot, partitions, offsets/ranges.
2. **Does every record have clear identity and version?** Distinguish exact duplicates, updates, and conflicts.
3. **Are invalid records classified?** Never lose records silently via `filter`.
4. **Is equality keyed at the right level?** `Delivery.distinct()` differs from `Event.distinct()`.
5. **Are same-version conflicts detected?** Never pick by arrival order or amount.
6. **Is the sort key deterministic?** Descending amount, ascending ID; overflow-safe comparator.
7. **Are `limit/skip` placed properly?** Only limit sorted canonical sets for global top/pages.
8. **Are you computing global or per-group top-K?** Apply limits at the right group boundary.
9. **Is memory cost acceptable?** Sort buffers, distinct state, grouping cardinality.
10. **Tested against a sequential oracle?** Verify top-K, per-key totals, counts, exact duplicates, conflicts.
11. **Can it replay/restore?** In streaming, sources and keyed state need checkpoints.
12. **Is output eligible for final?** `reconciliation=PASS` must never mask `qualityStatus=BLOCKED`.

### 24.3. Key Takeaways

- `sorted`, `distinct`, and `limit` are **intermediate operations**; Streams evaluate on demand when a terminal operation consumes the pipeline.
- **`sorted` establishes order**, **`distinct` removes equals-duplicates**, **`limit/skip` select a prefix/page** of the upstream pipeline. They **do not automatically understand** business identities or versions.
- Comparators must be sound and have a **deterministic tie-breaker**; never use subtraction prone to overflow as a comparator.
- **Reordering operators can change results**: `sorted→limit` differs from `limit→sorted`; `distinct→limit` differs from `limit→distinct`.
- **Exact duplicates differ from version updates and conflicts.** Picking the highest version is valid only for replacement-snapshot semantics after checking same-version conflicts.
- **Global top-K differs from per-group top-K**; pagination requires total ordering and consistent snapshots.
- `sorted().limit(K)` can consume substantial RAM; a bounded heap saves memory **only for ranking**, not dedup state.
- **Parallel Stream is not distributed streaming**, and `unordered()` is allowed only when order carries no business meaning.
- **Java Streams do not automatically provide checkpoints, watermarks, historical dedup, or sink transactions.** DATA_PROCESSING systems need extra protocols for batch/streaming/replay reliability.
- **Reconciliation is multi-layered:** complete source, full delivery classification, accurate canonicals, per-SKU totals, accurate ranking/top-K, then quality gate and publication.

In **DATA_PROCESSING**, sorting, deduplicating, and limiting results take only a few lines of Java Stream code, yet making them **correct and verifiable** requires knowing which population is processed, what defines the same event, which version holds authority, which order represents business truth, and when outputs are cleared for publication. **Limit output row counts only after establishing source coverage, identity, versions, and data quality.**

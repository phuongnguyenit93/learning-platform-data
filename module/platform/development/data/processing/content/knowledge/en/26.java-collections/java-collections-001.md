# Choosing List, Set, and Map by Data Operation

## 1. Choose Data Structures from Operations, Not Just Class Names

In the **DATA_PROCESSING** module, a pipeline typically reads sources from collections, files, queries, or events; normalizes, filters, transforms, deduplicates, sorts, joins, groups, and aggregates using Java Collections/Stream API or batch, streaming, and distributed systems. Before writing `new ArrayList<>()` or `new HashMap<>()`, you need to determine the **data unit**, **operations to perform**, **invariants to preserve**, **data volume**, and **state lifetime**.

The three core interfaces make different promises:

- **`List<E>`**: a positional sequence of elements; **allows duplicates**; useful when you need ordered traversal, index access, or to preserve source occurrences.
- **`Set<E>`**: a collection of **unique elements according to the implementation's equality semantics**; useful when you need membership checking or distinctness.
- **`Map<K,V>`**: maps each **unique key** to a value; useful when you need lookup, state updates, indexing, grouping, or aggregation by key. `Map` does **not** extend `Collection`; its views such as `values()`, `keySet()`, and `entrySet()` have collection/set forms.

Crucially, choosing an interface **does not by itself determine** iteration order, the speed of every operation, data durability, or concurrency capability. Those are properties of the **implementation**, how keys/values are constructed, and the contract of the entire pipeline.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish between a **sequence of occurrences**, a **set of unique values**, and a **key→value mapping**.
2. Choose `ArrayList`, `LinkedList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `HashMap`, `LinkedHashMap`, `TreeMap`, and `EnumMap` when appropriate.
3. Explain the `equals()`, `hashCode()`, and `Comparator` contracts and the risk of mutable keys.
4. Select structure types for filtering, deduplication, frequency counting, grouping, joining, latest-by-key, and aggregations.
5. Distinguish `Stream.distinct()`, `Collectors.toSet()`, `groupingBy()`, `toMap()`, and `toList()` against actual requirements.
6. Estimate complexity, number of keys/groups, memory size, and the cost of retaining full records.
7. Understand the limits of in-memory structures in large batch, streaming, multi-threaded, and distributed processing.
8. Write Java 17 programs that verify invariants, ordering, duplicates, currencies, and tie-breaking.

### 1.2. Quick Decision Questions

| Business Question | Starting Structure | Why |
| --- | --- | --- |
| Must retain **every occurrence**, including two duplicate records | `List<Record>` | Positional, allows duplicates |
| Only need to check whether an ID has appeared within **a single run's scope** | `Set<EventId>` | Membership/uniqueness |
| Count occurrences by customer ID | `Map<CustomerId, Long>` | One counter per key |
| Retain **all records** per customer | `Map<CustomerId, List<Record>>` | Each key maps to a list of occurrences |
| Only need total amount/count by currency and customer | `Map<GroupKey, Summary>` | Compact state, does not retain all rows |
| Need to check if a key exists and also look up its value | `Map<Key, Value>` | Set does not return an associated value |
| Need distinct values **in order of appearance** | `LinkedHashSet<Value>` | Uniqueness and insertion order |
| Need to iterate keys **in ascending order** | `TreeMap<Key, Value>` | Sorted map by comparator |
| Need source processing order of records | `List<Record>` or sequential source | Do not rely on `HashMap` iteration |

### 1.3. Running Example

Suppose the source has six *occurrences*:

| Position | eventId | customerId | currency | amount |
| --- | --- | --- | --- | ---: |
| 0 | e1 | A | USD | 10.00 |
| 1 | e2 | B | USD | 5.00 |
| 2 | e3 | A | USD | 7.50 |
| 3 | e2 | B | USD | 5.00 |
| 4 | e4 | A | EUR | 3.00 |
| 5 | e5 | C | USD | 2.50 |

Row at position 3 is an exact duplicate of e2 in the example. However:

- A `List<Payment>` has **6 elements**, matching the number of occurrences read.
- A `Set<String>` of event IDs has **5 IDs**, if `eventId` is truly unique within this business scope.
- A `Map<String, Payment>` keyed by eventId has **5 entries**, but must specify how **conflicting duplicates** will be handled.
- A `Map<GroupKey, Summary>` after deduplication has four groups: A/USD, B/USD, A/EUR, C/USD.
- The USD aggregate is **25.00 USD** (10.00 + 5.00 + 7.50 + 2.50), EUR is **3.00 EUR**; do not merge EUR into USD without an exchange-rate policy.

These structures are **not interchangeable**: they represent different units and invariants.

## 2. List: Preserving Occurrences, Positions, and Order

`List<E>` is suitable when a pipeline needs to:

- Store a batch of records and iterate over **every occurrence**.
- Preserve order determined by the source or business logic.
- Access elements by index, paginate, or slice batches by position.
- Use `sort` to produce a deterministic order for reports.
- Store multiple versions/history of the same entity.
- Allow valid duplicates (for example, multiple purchases of the same SKU).

### 2.1. ArrayList Is Usually the Default Choice

`ArrayList` uses a resizable array, supporting average constant-time indexed reads and efficient sequential iteration. Appending at the end is **amortized O(1)**, though resizing involves an `O(n)` copy. Inserting/removing in the middle shifts elements in `O(n)`.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> ids = new ArrayList<>();
ids.add("e1");
ids.add("e2");
ids.add("e2");     // List allows duplicates.
System.out.println(ids.size()); // 3
System.out.println(ids.get(1)); // e2
~~~

Do not call `ArrayList.contains(id)` repeatedly across millions of IDs to deduplicate: each scan is **O(n)**, and total cost can become **O(N²)**. Use `HashSet` for membership checks when you do not need the full occurrence history in that operation.

### 2.2. LinkedList Is Not Automatically Faster

`LinkedList` is a doubly linked list. Adding/removing at the head/tail can be efficient, but indexed access is `O(n)` and each node incurs object/link overhead. In many data-processing batches, `ArrayList` offers better CPU locality and memory overhead.

If the goal is a FIFO queue, usually consider `ArrayDeque` for single-threaded use or bounded `ArrayBlockingQueue`/`LinkedBlockingQueue` for producer–consumer. **`LinkedList` is not the default optimal structure just because you need a queue.**

### 2.3. Which Order Is Preserved?

“Ordered” must be tied to a contract:

- **Encounter order**: iteration order of an ordered source, such as `ArrayList`.
- **Source sequence**: Kafka offset within the same partition, snapshot line number, or revision.
- **Event time order**: by `eventTime`; may differ from encounter order.
- **Business priority order**: by priority/price and tie-breaker.
- **Insertion order**: when elements are inserted into the structure.

`List` preserves insertion order **within that JVM**, but if a source stream has no encounter order or tasks process data in a distributed manner, the final merged order **cannot be inferred solely from using List**.

### 2.4. List.sort Mutates the List; Stream.sorted Produces a Different Iteration Result

~~~java
List<Integer> batch = new ArrayList<>(
    List.of(9, 2, 9, 1));
batch.sort(Integer::compareTo);
System.out.println(batch); // [1, 2, 9, 9]

// Without mutating source, collect a new result:
List<Integer> descending = batch.stream()
    .sorted(java.util.Comparator.reverseOrder())
    .toList();
System.out.println(descending); // [9, 9, 2, 1]
~~~

`Stream.toList()` (Java 16+) returns an **unmodifiable** `List` and does not guarantee a concrete type or identity with the source. If you need to add/remove/sort the result, create `new ArrayList<>(stream.toList())` or use an appropriate collector.

## 3. Set: Unique in What Sense?

`Set<E>` prevents two elements that are **equal under the implementation's rules** from coexisting. It is the choice for:

- Checking whether an eventId appears in a set.
- Collecting distinct customer IDs, currencies, or categories.
- Finding intersections, unions, and differences of value sets.
- Checking membership during large-scale filtering.
- Maintaining a set of seen keys within the **RAM scope** of a stage.
- Verifying uniqueness of an input snapshot.

### 3.1. HashSet

`HashSet` typically has **O(1)** average `add`, `contains`, and `remove` with good hash distribution and proper configuration. It makes no guarantee about iteration order.

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> seen = new HashSet<>();
System.out.println(seen.add("e1")); // true
System.out.println(seen.add("e2")); // true
System.out.println(seen.add("e2")); // false
System.out.println(seen.size());    // 2
~~~

Do not rely on `HashSet` iteration order as a meaningful output order. Order can change on resize, data/runtime changes, or code versions.

### 3.2. LinkedHashSet When First-Seen Order Is Needed

`LinkedHashSet` preserves insertion order alongside uniqueness. For example:

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

List<String> input =
    List.of("B", "A", "B", "C", "A");

Set<String> firstSeen = new LinkedHashSet<>(input);
System.out.println(firstSeen); // [B, A, C]
~~~

This is **order of appearance in the input list**. With parallel/unordered/distributed sources, it does not mean “first appearance system-wide” unless tie-breakers and global ordering are defined.

### 3.3. TreeSet When a Sorted Set Is Needed

`TreeSet` typically performs `add`/`contains`/`remove` in **O(log K)** and iterates in natural order or by a `Comparator`. It fits **sorted** distinct keys or range queries; however, determining “duplicates” relies on the comparator returning 0, so it must be **consistent with equals** if you want to preserve the `Set` contract.

~~~java
import java.util.Set;
import java.util.TreeSet;

Set<Integer> sorted = new TreeSet<>(
    java.util.List.of(9, 1, 9, 4));
System.out.println(sorted); // [1, 4, 9]
~~~

Do not use a comparator that compares only timestamps if two different events share the same timestamp and both must be kept. In `TreeSet`, they may be treated as “equal”, causing one event to be lost. A record comparator needs a tie-breaker such as eventId or revision when the domain requires it.

### 3.4. EnumSet and Small-Domain Value Sets

If values are an `enum`, `EnumSet` can be very compact and fast, such as a set of valid statuses. However, `EnumSet` cannot contain null and works only with a single enum type; it does not apply to deduplicating arbitrary event IDs.

### 3.5. Set Does Not Guarantee Durable Deduplication by Itself

An in-RAM `HashSet<EventId>` vanishes when the JVM dies; nor does it synchronize across multiple workers. If the source replays an event that already produced a database side effect before the checkpoint committed, a fresh empty Set may fail to detect the duplicate.

For pipelines that must not duplicate side effects, use a **durable idempotency ledger, unique key/transaction, or dedup state checkpoint** with retention matching the replay horizon. `Set` is only an **internal data structure** supporting the algorithm.

## 4. Map: One Key to One Value or State

`Map<K,V>` models a mapping from **key** to **value**, usable for:

- Looking up reference values by ID.
- Latest snapshot by orderId.
- Counter/frequency map by customerId.
- Partial sums by group key.
- In-memory index for joins.
- Keyed window state within a stage.
- Mapping from eventId to payload fingerprint to distinguish duplicates from conflicts.

### 4.1. HashMap and Basic Operations

`HashMap` typically supports `get`, `put`, `containsKey`, and `remove` in O(1) average time, with no guaranteed iteration order. A key maps to **one** value at a time.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> count = new HashMap<>();
count.put("A", 1);
count.put("A", 2); // Replaces the old value for A.

count.merge("A", 1, Integer::sum);
System.out.println(count.get("A")); // 3
System.out.println(count.size());   // 1
~~~

If `put(eventId, event)` is called when the key already exists, the old value is overwritten. This can be right for **latest-by-key** if guarded by a version check, but it can **hide duplicate conflicts** if used for deduplication.

### 4.2. Distinguishing containsKey from get==null

If the implementation allows null values, `get(k)==null` can mean either **the key is absent** or **the key is mapped to null**. Use `containsKey(k)` or define values to never be null.

~~~java
Map<String, String> status = new HashMap<>();
status.put("A", null);

System.out.println(status.get("A"));         // null
System.out.println(status.containsKey("A")); // true
~~~

In real data processing, it is usually better to define an explicit type such as `Optional` at API boundaries or domain statuses `MISSING/UNKNOWN` rather than overloading null for multiple meanings.

### 4.3. LinkedHashMap: Intentional Iteration Order

`LinkedHashMap` iterates in insertion order by default; it has an **access-order** configuration useful for LRU-like maps, though it does not inherently provide bounded eviction or thread safety.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> firstInserted =
    new LinkedHashMap<>();
firstInserted.put("B", 1);
firstInserted.put("A", 2);
firstInserted.put("B", 3);
System.out.println(firstInserted.keySet()); // [B, A]
~~~

Updating B does not change normal insertion order. In access-order mode, reading via `get` can alter iteration order; be clear on this if using it for caches, audits, or order-sensitive output.

### 4.4. TreeMap: Sorted by Key

`TreeMap` keeps keys in natural order or by comparator, with core operations around **O(log K)**. Suitable when you need range scans or output sorted by key.

~~~java
import java.util.Map;
import java.util.TreeMap;

Map<Integer, String> byHour = new TreeMap<>();
byHour.put(12, "noon");
byHour.put(8, "morning");
System.out.println(byHour.keySet()); // [8, 12]
~~~

Comparator returning 0 means two keys are treated as the same key by `TreeMap`, even if their `equals` methods differ. Do not use a comparator missing tie-breakers for entity keys.

### 4.5. EnumMap, IdentityHashMap, and When Not to Use Them

`EnumMap` fits enum keys and is optimized for enum value sets; it does not accept null keys. `IdentityHashMap` compares keys using `==` instead of `equals`, so it is **unsuitable for business IDs**, even if two strings have identical content. It only fits object-identity use cases such as internal graph traversal.

## 5. Complexity and Memory Comparison

With N as the number of elements in a sequence and K as the number of unique keys/elements (estimated under normal structural assumptions):

| Structure | Insert | Lookup/membership | Remove | Full traversal | Iteration order |
| --- | --- | --- | --- | --- | --- |
| `ArrayList` | End: amortized O(1); middle O(N) | By index O(1); contains O(N) | End O(1); middle O(N) | O(N) | Position in List |
| `LinkedList` | Head/tail O(1) | By index/contains O(N) | Head/tail O(1); search then remove O(N) | O(N) | Position in List |
| `HashSet` | Average O(1) | Average O(1) | Average O(1) | O(K) by size/capacity | Not guaranteed |
| `LinkedHashSet` | Average O(1) | Average O(1) | Average O(1) | O(K) | Insertion order |
| `TreeSet` | O(log K) | O(log K) | O(log K) | O(K) | Comparator order |
| `HashMap` | Average O(1) | Average O(1) | Average O(1) | O(K) by capacity | Not guaranteed |
| `LinkedHashMap` | Average O(1) | Average O(1) | Average O(1) | O(K) | Insertion/access order |
| `TreeMap` | O(log K) | O(log K) | O(log K) | O(K) | Comparator order |

These figures are common generalizations, **not guaranteed runtime SLAs**. Hash collisions, resizing, object sizes, GC, CPU cache, comparator cost, and concurrency can change behavior significantly. Java `HashMap` can use tree bins for collisions under certain conditions, but that should not excuse unstable hashes or poorly designed custom keys.

### 5.1. Major Difference: Retaining Raw Data vs. Aggregated State

- `List<Row>` holds **N references** and may retain all N row objects.
- `Set<Key>` holds **K keys** for membership checks without retaining every raw event.
- `Map<Key, Long>` holds **K counters**.
- `Map<Key, List<Row>>` holds **N rows + K groups**, plus overhead from many lists.
- `Map<Key, Summary>` holds **K summaries** if Summary has fixed size.
- `TreeMap` has node links and comparator costs; `HashMap` has capacity/load factor overhead.

With one million records and only 10,000 groups, keeping every `List<Row>` per group can consume far more RAM than storing just `(count,sum)` per group. However, **K can approach N** under high cardinality; even a summary map can exceed the memory budget.

### 5.2. Memory and Key Size

Do not count only rows. An event ID that is a string several hundred characters long, a composite key containing multiple Strings, or BigDecimal values carry object overhead. If input JSON payloads are large, a map holding references to full objects can accidentally retain entire payloads on the heap.

Budget by **records, bytes, keys, state lifetime, and inflight requests**; never claim an O(K) HashMap is small enough for every K.

## 6. equals, hashCode, and Comparator Are Data Contracts

For `HashSet`/`HashMap`, two logically equal keys must have **equal hashCodes**:

\[
a.equals(b) \Rightarrow a.hashCode() = b.hashCode().
\]

The converse is **not required**: two different keys may collide in hash, yet the map/set must still distinguish them via `equals`.

### 6.1. Records Are Often Convenient for Value Keys

Java 17 `record` automatically generates `equals` and `hashCode` from its components. For composite keys:

~~~java
record GroupKey(String customerId, String currency) {}

GroupKey x = new GroupKey("A", "USD");
GroupKey y = new GroupKey("A", "USD");

System.out.println(x.equals(y));                  // true
System.out.println(x.hashCode() == y.hashCode()); // true
~~~

However, `record` **does not freeze nested objects inside**: if a component is a mutable `List` and the list changes after the record is used as a key, its hash/equality can change. Use genuinely immutable components (String, enum, primitives, Instant...) or defensive copies.

### 6.2. Mutable Keys Break Lookup

~~~java
import java.util.HashMap;
import java.util.Map;

final class MutableKey {
    String id;
    MutableKey(String id) { this.id = id; }
    @Override public boolean equals(Object other) {
        return other instanceof MutableKey k
            && java.util.Objects.equals(id, k.id);
    }
    @Override public int hashCode() {
        return java.util.Objects.hashCode(id);
    }
}

Map<MutableKey, String> map = new HashMap<>();
MutableKey key = new MutableKey("A");
map.put(key, "value");
key.id = "B"; // Wrong: mutating state affecting hashCode.
~~~

After mutation, `get(key)` or `remove(key)` is no longer reliable. **Do not do this in production.** Choose immutable keys, canonicalized before insertion.

### 6.3. Comparator Equality Can Drop Records

~~~java
record Event(String id, long eventTime) {}

java.util.Comparator<Event> byTimeOnly =
    java.util.Comparator.comparingLong(
        Event::eventTime);

java.util.Set<Event> events =
    new java.util.TreeSet<>(byTimeOnly);

events.add(new Event("e1", 1000));
events.add(new Event("e2", 1000));

System.out.println(events.size()); // 1
~~~

Two events with different IDs but the same eventTime are treated as equal by the comparator. If the goal is to sort **both** records, use `List.sort` with a comparator that includes a tie-breaker:

~~~java
java.util.Comparator<Event> byTimeThenId =
    java.util.Comparator.comparingLong(Event::eventTime)
        .thenComparing(Event::id);
~~~

If distinctness by business key is needed, do not use an eventTime comparator to “dedup”; use a contracted business ID.

### 6.4. Canonical Keys Must Be Defined

In data processing, two representations of a code may differ by whitespace, Unicode normalization, case, or source system. Before inserting into a Set/Map:

- Decide whether to trim/collapse whitespace.
- Specify case sensitivity per domain; do not blindly lowercase all IDs.
- Consider Unicode NFC if business rules consider canonically equivalent accented forms equal.
- Define handling for null/blank keys: reject, quarantine, or group into a controlled `UNKNOWN` bucket.
- For composite keys, use a record/explicit components rather than ambiguous string concatenation.

For example, `(tenant="AB", id="C")` and `(tenant="A", id="BC")` both produce `"ABC"` if concatenated arbitrarily. Use `record CustomerKey(String tenant, String id)` to keep them distinct.

## 7. Mutability, null, and Factories in Java 17

### 7.1. List.of, Set.of, Map.of

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> list = List.of("A", "B");
Set<String> set = Set.of("A", "B");
Map<String, Integer> map = Map.of("A", 1, "B", 2);
~~~

These factories create **unmodifiable** collections/maps that disallow null elements/keys/values. `Set.of("A","A")` and `Map.of("A",1,"A",2)` throw exceptions on duplicates; do not use them to **silently deduplicate** inputs that contain duplicates.

Do not confuse `unmodifiable` with **deep immutable**: elements that are mutable objects can still be mutated. Protect nested lists/maps if they represent a state snapshot.

### 7.2. Arrays.asList and Collections.unmodifiableList

`Arrays.asList(array)` creates a fixed-size list **backed by the array**: `set` can replace elements, but `add/remove` are disallowed. `Collections.unmodifiableList(original)` is a **view**: you cannot modify through the view, yet original can continue changing and the view reflects those changes.

If a snapshot is needed:

~~~java
List<String> mutable =
    new java.util.ArrayList<>(List.of("A", "B"));

List<String> snapshot = List.copyOf(mutable);
mutable.add("C");

System.out.println(snapshot); // [A, B]
~~~

`List.copyOf` creates an unmodifiable list and a snapshot of the element list at creation time (referencing the elements, not deep-copying each element); it requires no nulls.

### 7.3. Stream.toList and Collectors.toList

`stream.toList()` in Java 17 returns an unmodifiable list. `Collectors.toList()` makes **no guarantee** about concrete type, mutability, serializability, or thread safety; it may happen to behave like a mutable list in one implementation, but do not depend on that contract.

If a mutable result is needed, use:

~~~java
List<String> mutableResult = ids.stream()
    .filter(id -> !id.isBlank())
    .collect(java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new));
~~~

### 7.4. Null in HashMap and ConcurrentHashMap

`HashMap` supports one null key and null values, whereas `ConcurrentHashMap` supports neither null keys nor null values. `TreeMap` with natural ordering normally rejects null keys; a custom comparator can alter handling, but it must be explicit.

Do not mix `null` for “missing” in the source and “not yet computed” in state. Defining explicit status types helps prevent bugs with `computeIfAbsent` and `merge`.

## 8. Data Operations and Structure Selection

| Operation | Structure | Principle |
| --- | --- | --- |
| Filter while preserving occurrence order | `List<Row>` or sequential Stream | Do not drop valid duplicates |
| Check whether an ID was seen | `Set<Id>` | Requires appropriate scope/retention |
| Keep IDs in order of appearance | `LinkedHashSet<Id>` | Clear encounter order |
| Find intersection between two sources | `Set<Key>` on smaller side + scan other side | Control memory K |
| Frequency count | `Map<Key,Long>` | One counter per key |
| Latest snapshot per entity | `Map<Id,Record>` | Requires revision/time + tie-breaker |
| Group full rows | `Map<Key,List<Row>>` | RAM O(N+K) |
| Group count/sum | `Map<Key,Summary>` | RAM O(K) with fixed-size state |
| Small dimension join | `Map<JoinKey,Dimension>` | Unique key and snapshot version |
| One-to-many lookup | `Map<Key,List<Row>>` | Needs fanout/memory budget |
| Sort distinct keys | `TreeSet<Key>` or sort List | Comparator must not drop values |
| Windowed aggregate | `Map<(Key,Window),State>` in bounded scope | TTL/watermark/checkpoint |
| LRU cache | Access-order `LinkedHashMap` with eviction policy | Not inherently thread-safe or durable |
| Parallel counters | `ConcurrentHashMap<Key,LongAdder>` per contract | Not atomic multi-key snapshot by default |
| Ordered batch output | `List` + total-order comparator | Separate encounter order from business order |

**Practical rule:** determine the **question** first, then pick the structure. “I want to compute the total per customer” differs from “I want to retain every transaction for each customer,” even though both may use a Map.

## 9. Complete Java 17 Example: From Occurrences to Set and Map Aggregate

The following example uses a small source of six occurrences, where e2 appears twice identically. We want to:

1. Preserve all **6 occurrences** in a `List`.
2. Deduplicate by `eventId` using `Map<String,Payment>` to **detect conflicts**, not merely drop duplicate records.
3. Record the list of unique IDs in encounter order.
4. Compute `(sum,count)` by `(customerId,currency)` without retaining all raw rows inside each group.
5. Reconcile USD and EUR **separately**.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class CollectionsPipelineExample {

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {
        Summary add(Payment payment) {
            return new Summary(
                Math.addExact(count, 1L),
                sum.add(payment.amount()));
        }

        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                sum.add(other.sum()));
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null
                || p.eventId().isBlank()
                || p.customerId() == null
                || p.customerId().isBlank()
                || p.currency() == null
                || !(p.currency().equals("USD")
                     || p.currency().equals("EUR"))
                || p.amount() == null
                || p.amount().signum() < 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException(
                "Invalid payment");
        }
    }

    static Map<String, Payment> dedup(
            List<Payment> occurrences) {

        Map<String, Payment> unique =
            new LinkedHashMap<>();

        for (Payment p : occurrences) {
            validate(p);
            Payment previous = unique.putIfAbsent(
                p.eventId(), p);

            if (previous != null && !previous.equals(p)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + p.eventId());
            }
        }
        return unique;
    }

    static Map<GroupKey, Summary> summarize(
            Iterable<Payment> uniquePayments) {

        Map<GroupKey, Summary> grouped =
            new LinkedHashMap<>();

        for (Payment p : uniquePayments) {
            GroupKey key =
                new GroupKey(p.customerId(), p.currency());

            grouped.compute(key, (k, old) ->
                old == null
                    ? new Summary(1L, p.amount())
                    : old.add(p));
        }
        return grouped;
    }

    static BigDecimal sumCurrency(
            Map<GroupKey, Summary> groups,
            String currency) {

        return groups.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals(currency))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Payment> occurrences = new ArrayList<>(
            List.of(
                new Payment("e1", "A", "USD",
                    new BigDecimal("10.00")),
                new Payment("e2", "B", "USD",
                    new BigDecimal("5.00")),
                new Payment("e3", "A", "USD",
                    new BigDecimal("7.50")),
                new Payment("e2", "B", "USD",
                    new BigDecimal("5.00")), // duplicate
                new Payment("e4", "A", "EUR",
                    new BigDecimal("3.00")),
                new Payment("e5", "C", "USD",
                    new BigDecimal("2.50"))
            )
        );

        Map<String, Payment> unique =
            dedup(occurrences);

        Set<String> uniqueIds =
            new LinkedHashSet<>(unique.keySet());

        Map<GroupKey, Summary> grouped =
            summarize(unique.values());

        System.out.println(occurrences.size()); // 6
        System.out.println(unique.size());      // 5
        System.out.println(uniqueIds);
        // [e1, e2, e3, e4, e5]

        System.out.println(grouped.get(
            new GroupKey("A", "USD")));
        // Summary[count=2, sum=17.50]

        System.out.println(sumCurrency(grouped, "USD"));
        // 25.00
        System.out.println(sumCurrency(grouped, "EUR"));
        // 3.00

        if (unique.size() != 5
                || grouped.size() != 4
                || sumCurrency(grouped, "USD")
                   .compareTo(new BigDecimal("25.00")) != 0
                || sumCurrency(grouped, "EUR")
                   .compareTo(new BigDecimal("3.00")) != 0) {
            throw new AssertionError("Reconciliation failed");
        }
    }
}
~~~

### 9.1. Why Are Three Structures Needed?

- `occurrences` is a `List` because **duplicate source rows** still need to be observable for audit.
- `unique` is a `Map` because a bare `Set<eventId>` would lose the payload needed to compare an **exact duplicate** against a **conflict**.
- `uniqueIds` is a `LinkedHashSet` to illustrate the set of unique IDs in first-seen order. In this program the `LinkedHashMap` already preserves key encounter order; creating an additional Set only makes sense if downstream requires a set-typed contract.
- `grouped` is a `Map<GroupKey,Summary>` because the problem only needs count/sum, without retaining every transaction in a `List` per customer.

### 9.2. Arithmetic Correctness

The USD total is e1 + e2 + e3 + e5 = 10.00 + 5.00 + 7.50 + 2.50 = **25.00**. EUR is **3.00**. The replayed e2 must not add another 5.00. `BigDecimal` avoids binary floating-point representation errors for money. Do not add two currencies into one meaningless number.

`BigDecimal.equals` distinguishes scale (`1.0` and `1.00` are not equal), while `compareTo` compares numerical value. In the example, amounts are validated at scale=2 and totals are checked with `compareTo` for clarity; in production, currency scale/rounding rules must be enforced right at ingestion.

### 9.3. Program Limitations

An in-RAM `Map` **is not durable across crashes**. If the source can replay after a JVM restart or across multiple workers, you need durable idempotency state/unique storage or an appropriately scoped checkpoint protocol. The program also holds the entire input `List`, suitable for demos or small batches, not for reading unbounded datasets.

`LinkedHashMap` iterates in encounter order, which does not guarantee **global order** if inputs arrive from multiple Kafka partitions or distributed tasks. When outputs require deterministic ordering, sort using a defined comparator and tie-breaker.

## 10. Dedup: Membership Only or Retaining Payload?

There are three distinct requirements:

| Requirement | Structure | Duplicate Handling |
| --- | --- | --- |
| Only answer “has this ID been seen?” | `Set<EventId>` | `add` returns false |
| Keep the first record for each ID | `LinkedHashMap<EventId,Event>` | `putIfAbsent`, compare payload when needed |
| Keep the latest record by revision | `Map<EntityId,VersionedRecord>` | `merge`/`compute` + revision guard |
| Detect conflicting replays | `Map<EventId,FingerprintOrEvent>` | Compare content, quarantine conflicts |
| Guarantee once-only effect after crash | Durable ledger/unique constraint | Atomic transaction/idempotency |

### 10.1. Set Answers Only One Question

~~~java
Set<String> seen = new java.util.HashSet<>();
if (!seen.add(eventId)) {
    // Duplicate within the scope of the current Set.
}
~~~

This snippet assumes `eventId` is already canonical and non-null. This line **does not know** whether the replay carries the same account/amount or was modified. If financial data requires conflict auditing, use a Map or durable ledger with a payload hash.

### 10.2. Do Not Use HashSet<Payment> When Uniqueness Is by eventId

If a `record Payment` has components `(eventId, amount, currency, customerId)`, the record's `equals` compares **all components**. Two records with the same eventId but different amounts will be considered distinct by the Set and both will coexist. If business rules define uniqueness by `eventId`, use `Set<String>` or `Map<String, Payment>` keyed by eventId.

### 10.3. Separate Canonicalization and Deduplication

If the source defines `"abc"` and `"ABC"` as the same event ID, canonicalize before calling `HashSet.add`/`Map.putIfAbsent`. Do not blindly lowercase IDs if the domain specifies case sensitivity. Choosing the wrong key causes **false duplicates** or **missed duplicates**.

### 10.4. Bloom Filters Are Not Exact Sets

A Bloom filter can save RAM and support checking “definitely not seen” vs. “possibly seen,” but it has **false positives**. Do not use a Bloom filter as the final decision source to discard valid financial events without an exact check in a subsequent step.

## 11. Selecting the Latest Record Using Map and a Defined Ordering

When handling CDC updates or revisions, `Map<orderId,OrderUpdate>` keeps the selected record per key. However, “latest” must be defined by **sequence/revision**, not whichever worker happened to process last.

Standalone Java 17 example:

~~~java
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class LatestByKeyExample {

    record OrderUpdate(
        String orderId,
        long revision,
        String eventId,
        String status
    ) {}

    static final Comparator<OrderUpdate> ORDER =
        Comparator.comparingLong(OrderUpdate::revision)
            .thenComparing(OrderUpdate::eventId);

    static Map<String, OrderUpdate> latest(
            List<OrderUpdate> events) {

        Map<String, OrderUpdate> result = new HashMap<>();

        for (OrderUpdate event : events) {
            if (event.orderId() == null
                    || event.orderId().isBlank()
                    || event.eventId() == null
                    || event.eventId().isBlank()) {
                throw new IllegalArgumentException("Invalid event");
            }

            result.merge(
                event.orderId(), event,
                (oldEvent, newEvent) -> {
                    if (oldEvent.revision()
                            == newEvent.revision()
                            && !oldEvent.equals(newEvent)) {
                        // Two different payloads at the same revision:
                        // do not pick arbitrarily by arrival order.
                        throw new IllegalStateException(
                            "Conflicting revision");
                    }
                    return ORDER.compare(
                        oldEvent, newEvent) >= 0
                        ? oldEvent : newEvent;
                });
        }
        return result;
    }

    public static void main(String[] args) {
        List<OrderUpdate> records = List.of(
            new OrderUpdate("O1", 2L, "e2", "PAID"),
            new OrderUpdate("O1", 1L, "e1", "CREATED"),
            new OrderUpdate("O2", 1L, "e3", "OPEN"),
            new OrderUpdate("O1", 3L, "e4", "SHIPPED")
        );

        Map<String, OrderUpdate> latest =
            latest(records);

        System.out.println(latest.get("O1").status());
        // SHIPPED
        System.out.println(latest.get("O2").revision());
        // 1
    }
}
~~~

### 11.1. Why Not Keep the Last-Arrived Record?

If events arrive in revision sequence 3 → 1 → 2, unguarded `map.put(orderId,event)` ends up with revision 2 even though revision 3 is newer. With out-of-order data and replays, you must use an authoritative revision and a conflict policy.

### 11.2. What If Revisions Are Equal but Content Differs?

The example deliberately throws an exception when the same revision has different payloads. This is a **business conflict**, not something to resolve silently via lexicographic eventId. If the source defines an authoritative tie-breaker (source log sequence/transaction ID), it can be included in the comparator; it must be documented explicitly.

### 11.3. A Latest Map Does Not Store History

If auditing requires all transitions, `Map<Id,Latest>` is insufficient. You can simultaneously persist an **append-only history** or durable event store while using the Map as a current-state index. Do not keep an unbounded `List<Update>` in RAM per entity without retention/pagination.

## 12. Grouping: Map<Key,List<Row>> or Map<Key,Summary>?

Two distinct problems:

**A. Need to inspect every record in each group**

~~~java
Map<String, List<Payment>> byCustomer =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId));
~~~

In this snippet, `Payment` and `payments` are already defined. Default `groupingBy` uses a Map without guaranteed iteration order, and values are lists containing **all occurrences**. Use when you need history pagination, per-transaction export, or operations requiring full rows.

**B. Only need counts/sums**

~~~java
Map<String, Long> countByCustomer =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId,
            java.util.stream.Collectors.counting()));
~~~

You do not need to store `List<Payment>` per group just to know the count. For BigDecimal sum:

~~~java
Map<String, BigDecimal> sumByCustomer =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId,
            java.util.stream.Collectors.mapping(
                Payment::amount,
                java.util.stream.Collectors.reducing(
                    BigDecimal.ZERO, BigDecimal::add))));
~~~

The demo program in section 9 chose `Map<GroupKey,Summary>` to compute **count and sum** simultaneously without retaining all rows per key. `groupingBy` over a stream containing replays still counts **every occurrence**, so deduplicate beforehand if business rules require unique events.

### 12.1. O(N) vs. O(K) Memory

If N=5,000,000 rows and K=5,000 keys:

- Group-to-list still retains nearly **5,000,000 references** to rows alongside lists/keys.
- Group-to-summary retains roughly **5,000 summaries** and keys (plus any other input batch still retained).
- If K grows to 5,000,000 (one key per row), group-to-summary is also huge.

Measure `distinct_keys`, `max_group_size`, `state_bytes`, and `heap_peak`; do not look only at average Big-O while ignoring high cardinality and hot keys.

### 12.2. Aggregations Require Merge Properties

`SUM`, `COUNT`, and `MIN/MAX` can be partially aggregated and merged accurately when data is valid. For `AVG`, keep the `(sum,count)` pair and divide at the end; do not average group averages of different sizes. For `DISTINCT COUNT`, do not sum local distinct counts if the same ID can appear in multiple partitions.

## 13. Joining with Map: Unique Lookup and One-to-Many

An in-memory hash join typically builds an index from the smaller side and scans the larger side:

~~~text
orders by orderId -> Map<orderId, Order>
payments          -> scan & lookup orderId
                  -> join result
~~~

### 13.1. Unique Dimension Keys

If each `orderId` has only one valid `Order` in the snapshot:

~~~java
Map<String, Order> orderById = orders.stream()
    .collect(java.util.stream.Collectors.toMap(
        Order::orderId,
        java.util.function.Function.identity(),
        (oldOrder, newOrder) -> {
            throw new IllegalStateException(
                "Duplicate order ID in snapshot");
        }));
~~~

`Order` and `orders` are assumed application types/variables. The merge function here **rejects duplicate keys** instead of silently taking the last record. If upstream CDC provides revisions, select latest-by-key using a separate rule before building the dimension snapshot.

### 13.2. One-to-Many Requires Map<Key,List<Row>>

If one order has multiple payments:

~~~java
Map<String, List<Payment>> paymentsByOrder =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::orderId));
~~~

This snippet assumes `Payment.orderId()` exists in the join problem's model (unlike the example record in section 9). A `Map<orderId,Payment>` would **lose the other payments** if `put` overwrote them; use a List or an aggregate with merge semantics.

### 13.3. Fanout and Null Policy

A many-to-many join can produce an output count equal to the product of matching groups. If key A has 10,000 left rows and 5,000 right rows, a many-to-many join can emit **50 million** combinations—there is no magic avoiding that just by using HashMap.

For null join keys, you must define whether to reject, skip, quarantine, or match per SQL/domain semantics. Java `HashMap` accepts a null key, but you **should not** let all null IDs implicitly join into one giant group unless business rules want that.

### 13.4. When Not to Build a Map on the Smaller Source

“Small” must be evaluated in **bytes and cardinality**, not just row count. A 500,000-row dimension with large JSON payloads can exceed RAM. In such cases consider a source-side JDBC join, external hash join, partitioned join, or quota-bounded broadcast state depending on infrastructure.

## 14. Stream API: Calling a Collector Does Not Automatically Preserve Order

| API | Result | Key Caveat |
| --- | --- | --- |
| `filter`, `map` | Stream | Preserves encounter order if source is ordered and no unordered op intervenes, but evaluation is lazy |
| `distinct` | Distinct stream | By `equals/hashCode`; on ordered streams preserves first-occurrence semantics |
| `sorted` | Sorted stream | Requires proper comparator and tie-breaker |
| `toList()` | Unmodifiable List | Java 16+, encounter order if present |
| `collect(toSet())` | Set | No guaranteed implementation/iteration order |
| `collect(toCollection(LinkedHashSet::new))` | LinkedHashSet | Iterates in insertion order produced by collector from encounter order |
| `groupingBy(key)` | Map<K,List<T>> | No guaranteed map iteration order; retains many raw rows |
| `groupingBy(key,counting())` | Map<K,Long> | Counts occurrences by key |
| `toMap(key,value)` | Map<K,V> | Duplicate keys may throw an exception |
| `toMap(key,value,merge)` | Map<K,V> | Merge policy must match business rules |
| `partitioningBy(predicate)` | Map<Boolean,List<T>> | Splits into true/false, not a distributed partition count |
| `groupingByConcurrent` | Concurrent Map | Suitable for some parallel aggregations; does not guarantee order |

### 14.1. Example of distinct in Encounter Order

~~~java
List<String> ids = List.of("e2", "e1", "e2", "e3");

List<String> distinct = ids.stream()
    .distinct()
    .toList();

System.out.println(distinct); // [e2, e1, e3]
~~~

`distinct()` on an ordered stream can incur significant state/cost, especially with parallel streams; do not treat it as durable deduplication across restarts.

### 14.2. toMap with Duplicate Keys

~~~java
Map<String, Integer> lengthByKey =
    List.of("a", "bb", "ccc").stream()
        .collect(java.util.stream.Collectors.toMap(
            s -> s,
            String::length));
~~~

When `keyMapper` produces duplicates, the two-argument `toMap(keyMapper,valueMapper)` overload can throw `IllegalStateException`. This is helpful for catching violated key uniqueness, though you should catch/quarantine if the source contains valid duplicates.

You can also define a merge function:

~~~java
Map<String, Long> counts =
    ids.stream().collect(
        java.util.stream.Collectors.toMap(
            java.util.function.Function.identity(),
            ignored -> 1L,
            Math::addExact));
~~~

`Math.addExact` detects integer overflow rather than wrapping silently. With Parallel Streams, the merge function must **combine properly** and not depend on callback order, especially if values hold mutable state.

### 14.3. Downstream Collectors and Side Effects

Do not put external HTTP writes or unsynchronized updates to a shared mutable map inside `peek`/`map` just for brevity. Stream pipelines can be lazy, short-circuiting, parallel, or fail partway through; there is **no exactly-once side-effect guarantee**. If you need to write to a sink, use a separate stage with batching/inflight/backpressure, idempotency, retries, and checkpoints.

### 14.4. Concurrent Collectors Do Not Automatically Make a Job Distributed

`groupingByConcurrent` can assist Java parallel streams within **a single JVM**, but it does not ship data across nodes or checkpoint state. In distributed group-by, each worker maintains a partial Map; you need key-based repartitioning/merging, output transactions, and protection against partial retries double-counting.

## 15. Common Concurrency Bugs with Collections

`ArrayList`, `HashSet`, and `HashMap` are generally unsafe for concurrent mutation by multiple threads without synchronization. `ConcurrentModificationException` (fail-fast) signals some cases, **not a synchronization mechanism guaranteed to catch every race**.

### 15.1. Do Not Mutate ArrayList Arbitrarily from Multiple Worker Threads

~~~java
// Wrong if multiple threads call without synchronization:
List<String> shared = new java.util.ArrayList<>();
// worker-A: shared.add("e1");
// worker-B: shared.add("e2");
~~~

This can race and lose updates. Choose immutable handoff, a single owner thread, a thread-safe queue, or a guarded/synchronized collection depending on semantics.

### 15.2. ConcurrentHashMap and Per-Key Atomicity

`ConcurrentHashMap` allows concurrent access but **does not automatically make a multi-key transaction atomic**:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> counters =
    new ConcurrentHashMap<>();

counters.computeIfAbsent(
    "A", key -> new LongAdder()).increment();

System.out.println(counters.get("A").sum()); // 1
~~~

`LongAdder` fits high-contention counters, yet `sum()` is not an atomic snapshot against ongoing concurrent updates. If multi-key consistency is needed, use a snapshot/transaction or appropriate synchronization.

### 15.3. Map.merge and Remapping Functions

`Map.merge` is useful for single-threaded count/sum; `ConcurrentHashMap.merge` updates a key with concurrent atomicity per its contract. However, remapping functions should be **short and free of external side effects**, because concurrency/retry/error semantics are complex. Do not call payment APIs inside a remapping function.

### 15.4. Collections.synchronizedMap Needs Synchronization During Iteration Too

~~~java
Map<String, Integer> sync =
    java.util.Collections.synchronizedMap(
        new java.util.HashMap<>());

synchronized (sync) {
    for (Map.Entry<String, Integer> entry :
            sync.entrySet()) {
        // Iterate inside the lock under concurrent access.
        System.out.println(entry);
    }
}
~~~

This works within one process, though it can block threads for a long time on large maps. In streaming pipelines, it is better to minimize shared mutable state, partition by key, or keep per-key ownership to avoid lock contention.

### 15.5. Concurrent Collections Do Not Solve Source Ordering

Even if updating a `ConcurrentHashMap` is thread-safe, if two revisions of the same key are processed out of order, the one that finishes later may not be the newest revision. You need a version guard/compare-and-set logic and an authoritative source sequence separately.

## 16. Large Batches: Do Not Materialize Unboundedly into Collections

A batch can contain millions of records. Choosing the right `List/Set/Map` is only the first step; you must decide **how much data enters the JVM at once**.

### 16.1. Code Patterns Prone to Exhausting Memory

~~~java
// Dangerous for huge files:
List<String> all =
    java.nio.file.Files.readAllLines(inputPath);

// Stream may be lazy in the middle, but toList() materializes
// all final elements:
List<Payment> allPayments =
    paymentStream.toList();

// Retaining all rows of all groups:
Map<String, List<Payment>> allGroups =
    allPayments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId));
~~~

These snippets assume `inputPath`, `paymentStream`, and `Payment` belong to the application. The issue is that all of them can retain data proportional to **N** on the heap.

### 16.2. Bounded Batching Strategies

- Read with `BufferedReader`, cursors, or batch iterators; close resources with try-with-resources.
- Bound `List<Payment>` by `maxBatchRecords` **and** `maxBatchBytes`, not record count alone.
- If you need counts/sums, update `Map<GroupKey,Summary>` incrementally instead of building `Map<Key,List<Row>>`.
- If `distinct keys` are too numerous, use external aggregation, DB `GROUP BY`, partitioned files, or a state store.
- Bound pending/inflight batches and retry backlogs; do not use unbounded executor queues.
- Commit outputs via snapshot/manifest/transaction before marking source progress complete.
- For CSV, identify record boundaries properly and do not split bytes arbitrarily across quoted newlines.

### 16.3. Bounded Loop Example with Iterator

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

static <T> void consumeInBatches(
        Iterator<T> source,
        int maxBatchSize,
        java.util.function.Consumer<List<T>> sink) {

    if (maxBatchSize <= 0) {
        throw new IllegalArgumentException(
            "maxBatchSize > 0");
    }

    while (source.hasNext()) {
        List<T> batch = new ArrayList<>(maxBatchSize);
        while (batch.size() < maxBatchSize
                && source.hasNext()) {
            batch.add(source.next());
        }

        // Sink must have its own failure/commit contract.
        sink.accept(List.copyOf(batch));
    }
}
~~~

This is an illustrative helper, not an end-to-end safety guarantee: the source `Iterator` may need closing, byte size could exceed budget even with small batch counts, and if the sink throws after partial writes, retries require idempotency. Do not checkpoint the source merely because `sink.accept` was called unless the API guarantees durable commit.

### 16.4. Calculate Cardinality and Memory Before Choosing a Map

Let N = number of records, K = number of distinct keys, `maxGroupSize` = largest group. A ~1 KiB record with N=10 million can require at least ~9.5 GiB just for theoretical payload, excluding String/object/GC overhead. A `Map<Key,Summary>` can be fine if K=20,000, but completely different if K approaches 10 million.

When **top-K** is needed, consider a bounded heap or approximate algorithm with error bounds rather than sorting all keys. When approximate distinct counts suffice, sketches can save RAM, but never use an approximate structure to **drop transactions** when exactness is required.

## 17. Streaming: Collections Are State That Needs a Lifecycle

A streaming pipeline has no finite end, so you cannot keep every event in a `List` or every seen ID in a `HashSet` forever.

### 17.1. Keyed/Window State

Example of compact state:

~~~text
key = (customerId, currency, windowStart)
value = {sum, count, lastRevision}
~~~

A `Map<WindowKey,Summary>` can serve as state inside a worker, but requires:

- **Window boundaries** by event time, not confused with processing time.
- **Watermarks** and allowed lateness deciding when outputs can be emitted/closed.
- **State TTL** that does not evict before the correction/replay horizon.
- **Dedup state** with its own scope and retention.
- **Checkpoint/restore** if a worker crashes.
- **Output revisions/retractions** when late events update results.
- **Memory budget** across active windows × distinct keys.

### 17.2. High-Cardinality Keys and Hot Keys

If every event has a different customerId, K approaches N and the map grows without bound. If one customer accounts for 60% of input, that group can become a bottleneck even when the map has only a few keys.

Count/sum can be partially aggregated and merged; latest-by-key has revision guards; session/ordered state cannot split keys arbitrarily. Picking a Collection alone cannot solve skew and lifecycle.

### 17.3. An LRU Cache Is Not a Ledger

An access-order `LinkedHashMap` with `removeEldestEntry` can serve as a bounded cache. However, once an entry is evicted, a reappearing event ID may be treated as new. Never use an LRU cache as the **sole source of financial deduplication** when the source can replay beyond the eviction window.

### 17.4. Backpressure and Bounded Queues

A worker receiving 8,000 events/s while the sink processes 3,000/s builds backlog at roughly 5,000 events/s without throttling. `ArrayList` or `LinkedList` used as an unbounded queue can lead to OOM; consider bounded `BlockingQueue`, demand/credits, or broker pause per contract.

**Backpressure** limits how much data enters the system; **Collections** determine how received data is stored. A safe system must design both.

## 18. Distributed Processing: One Worker's Map Is Only a Local Result

Across multiple JVMs, a `HashMap<Key,Summary>` on worker A is not automatically shared with worker B. A `HashSet<EventId>` sees only events that arrived at that owner. Therefore:

- For group-by key, you need **key partitioning/co-location** or partial aggregation followed by merge.
- For cluster-wide distinct, you need repartitioning by identity or a shared dedup store enforcing uniqueness.
- For joins, both sides must be co-partitioned by the same key/plan, shuffled, or a small dimension broadcast.
- For operations requiring ordering, preserve source sequence/revision and handle rebalances.
- For retries, a partial summary may be emitted twice; merging requires partial IDs/versions and idempotency.

### 18.1. Partial Aggregates

~~~text
Worker-1: A/USD -> {count=2, sum=17.50}
Worker-2: A/USD -> {count=1, sum=2.50}

Merge by group key:
A/USD -> {count=3, sum=20.00}
~~~

If worker-1 retries and re-sends its summary, adding it twice produces count=5, sum=37.50. `Map.merge` **is only a computation**; it does not know which partial has already been applied. You need durable logical partial identity/transactions or checkpoint-aware aggregation.

### 18.2. HashMap.equals and Partition Routing Are Two Different Things

Business key equality determines whether two values belong to the same group. A hash partition function determines **which worker a key is routed to**. Hash collisions can occur: two distinct business keys land on the same partition; they must still be distinguished inside the Map.

When partition counts change, many keys can change owners. The old owner's `Map` must be snapshotted/transferred/restored with fencing if stateful; you cannot just change `P` and expect key state to magically appear on the new worker.

### 18.3. Map Order Is Not Global Sorted Output

Iterating a `TreeMap` on each worker produces **locally sorted** results, yet concatenating worker outputs in completion order does not create a global sort. Depending on requirements, you need non-overlapping range partitions, a merge sort, or a global ordering protocol.

### 18.4. State Schema and Resharding

Changing a `record GroupKey` component or canonicalization can change key semantics compared to before. Old checkpoint state may fail to deserialize or match keys after deployment. Version key schemas, hash plans, and state serializers; run migrations/canaries/reconciliation before changing production.

## 19. Common Design Mistakes and How to Fix Them

**Using List.contains in a large deduplication loop.** Each check is O(N), totaling O(N²). Use HashSet/Map by event identity and calculate memory budget.

**Using HashSet<Record> when uniqueness is by eventId.** Record.equals compares the full payload, so two payloads with the same eventId can coexist. Use `Map<eventId,Record>` and a conflict policy.

**Using HashMap.put for latest without a revision guard.** Late-arriving events overwrite newer state. Use merge/compute with source revision and a valid tie-breaker.

**Using TreeSet with a timestamp-only comparator.** Two events with the same timestamp lose one entry. Add a tie-breaker or sort a List if comparator distinctness is not desired.

**Relying on HashMap iteration order to write reports.** There is no order contract; use TreeMap or sort output.

**Using Map<String,List<Row>> for every COUNT/SUM.** Retains N raw rows unnecessarily; use Map<GroupKey,Summary>.

**Summing USD and EUR in one total.** Map key lacks currency, producing meaningless numbers; use a composite key including currency.

**Using a mutable key as a HashMap key.** Changing hash/equality after insertion breaks lookups; use immutable records.

**Using an in-RAM Set for end-to-end idempotency.** Restarts/multi-worker runs lose seen history; use a durable ledger/checkpoint with retention.

**Failing to handle null/blank keys.** All nulls silently land in an unintended UNKNOWN group, or collectors throw exceptions. Define explicit reject/quarantine/default policies.

**Confusing toList with a mutable ArrayList.** Java 17 Stream.toList is unmodifiable; copy when mutation is needed.

**Confusing an unmodifiable collection with an immutable payload.** Mutable elements can still change; use defensive copies/value objects.

**Using parallelStream to mutate a shared HashMap.** Data races and unpredictable side effects; use proper collectors/concurrent structures or owner-thread designs.

**Using ConcurrentHashMap for multi-key financial transactions.** Per-key atomicity does not commit debit/credit across two keys together; use business transactions.

**Failing to bound maps by distinct keys.** High-cardinality streams cause OOM; apply TTL, external state/partitioning, and metrics.

**Failing to handle merge results after replays.** Partial Maps may be summed twice; use partial identity and checkpoint/sink idempotency.

**Clearing Set/Map state on worker rebalance.** New owners lose dedup/window state; perform snapshot/handoff per framework.

**Skipping payload conflict checks during deduplication.** A reused ID with a different amount is silently dropped; audit/quarantine conflicts.

**Calling List.sort on an unmodifiable list.** Throws UnsupportedOperationException; create a mutable copy before sorting.

**Assuming Java Stream API is a streaming engine.** Java Streams normally operate on finite/local sources; they lack built-in checkpoints, watermarks, distributed state, and backpressure.

## 20. Test Matrix for Choosing List, Set, and Map

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | List adds two equal elements | Size increases by two; both occurrences retained |
| T02 | List preserves source encounter order | `get(i)` matches insertion position |
| T03 | ArrayList insert/remove in middle | Indices shift properly |
| T04 | Repeated ArrayList.contains on large N | Benchmark detects O(N²) pattern |
| T05 | Stream.toList followed by add | UnsupportedOperationException |
| T06 | Collectors.toCollection(ArrayList::new) | Produces mutable list |
| T07 | Arrays.asList followed by add | Size cannot be changed |
| T08 | List.copyOf snapshot with mutable original | Adding to original does not alter snapshot |
| T09 | List.of with null | Throws NullPointerException |
| T10 | Set.of containing duplicate | Throws IllegalArgumentException |
| T11 | Set.of with null | Throws NullPointerException |
| T12 | HashSet.add same ID a second time | Returns false; size does not increase |
| T13 | LinkedHashSet("B","A","B") | Iterates B, A |
| T14 | TreeSet integers from input 9,1,9,4 | [1,4,9] |
| T15 | TreeSet comparator by timestamp only | Test catches two events with different IDs treated as duplicate |
| T16 | TreeSet comparator with ID tie-breaker | Retains both events sharing timestamp |
| T17 | HashMap.put duplicate key | Old value is replaced |
| T18 | HashMap.merge count | Increments value per key correctly |
| T19 | HashMap get null when absent | Does not infer a null mapping |
| T20 | HashMap.containsKey with null value | Recognizes key presence |
| T21 | HashMap iteration order | Does not rely on fixed order |
| T22 | LinkedHashMap insertion order | Updating existing key keeps its position |
| T23 | TreeMap with numeric keys | Iterates in ascending order |
| T24 | EnumMap with enum key | Looks up valid keys, no nulls |
| T25 | IdentityHashMap with same-content different String objects | Not used for business key equality |
| T26 | Two GroupKey records with identical components | Consistent equals/hashCode |
| T27 | Hash collision between distinct keys | Map still distinguishes them via equals |
| T28 | Mutable key modifying field after put | Test detects broken lookup |
| T29 | Composite keys (AB,C), (A,BC) | Records remain distinct |
| T30 | Domain-specific Unicode normalization | Canonical keys match if policy requires |
| T31 | Case-sensitive IDs | Not blindly lowercased into the same ID |
| T32 | Null eventId | Reject/quarantine, never merge blindly |
| T33 | Exact e2 replay | Deduplicated; does not add 5.00 a second time |
| T34 | e2 replay with different amount | Reports CONFLICT, never silently dropped |
| T35 | Unique event IDs after dedup | 5 |
| T36 | GroupKey(A,USD) count/sum | 2 and 17.50 |
| T37 | USD total | 25.00 |
| T38 | EUR total | 3.00 |
| T39 | Do not mix USD/EUR | GroupKey includes currency |
| T40 | Latest order revisions 2,1,3 | Selects revision 3 |
| T41 | Same revision different payload | Reports conflict |
| T42 | groupingBy returning full lists | Keeps all occurrences in groups |
| T43 | groupingBy(...,counting()) | Counts occurrences per key |
| T44 | BigDecimal sum with valid scale | No double floating-point errors |
| T45 | AVG from partials of different sizes | Merges sum/count, not average-of-averages |
| T46 | toMap duplicate key without merge | Fails per contract |
| T47 | toMap duplicate key with valid merge | Correct result per policy |
| T48 | Stream.distinct on ordered List | Preserves first-seen ID order |
| T49 | parallelStream mutating shared HashMap | Test exposes unsafe design |
| T50 | ConcurrentHashMap + LongAdder | Counter adds up after quiesce |
| T51 | Multi-key transaction using ConcurrentHashMap | Does not claim cross-key atomicity |
| T52 | One-to-many join with single-value Map<Key,Value> | Test detects dropped matches |
| T53 | Map<Key,List<Row>> with huge fanout | Measures/caps bytes/memory |
| T54 | Group cardinality K near N | Alerts on oversized state |
| T55 | Batch size 1,000 with large per-row payload | Separate byte budget |
| T56 | In-RAM dedup Set after JVM restart | Exposes non-durability limitation |
| T57 | Same partial aggregate emitted twice | Idempotent merge/checkpoint prevents double count |
| T58 | Hot key taking 70% of events | Detects skew despite valid hashes |
| T59 | Worker rebalance changing state owner | Snapshot/restore instead of wiping state |
| T60 | Global sort from worker-local TreeMaps | Does not assume global sort |
| T61 | Late event correction into old window | State/output version updates properly |
| T62 | State TTL shorter than replay horizon | Test detects duplicate risk |
| T63 | Source offset ack before sink commit | Test exposes data loss risk |
| T64 | Input snapshot changes between attempts | Reject mismatch; do not reuse stale key map |
| T65 | Group result has right count but wrong IDs | Event identity reconciliation catches it |
| T66 | Map snapshot containing mutable elements | Test exposes shallow immutability |
| T67 | TreeMap comparator inconsistent with equals | Warns about key collapse |
| T68 | High-contention counter during updates | Does not treat LongAdder.sum as atomic snapshot |
| T69 | Retried outputs from multiple tasks | One logical partial never merged twice |
| T70 | New source using different sourceSystem with same eventId | Scoped dedup identity does not misclassify |

### 20.1. Invariants to Reconcile

For the six-occurrence list in section 9's example:

\[
N_{\mathrm{occurrences}}=6
= N_{\mathrm{uniqueEvents}}+N_{\mathrm{duplicateOccurrences}}
=5+1.
\]

When only one of the two e2 occurrences is counted:

\[
\sum_{\mathrm{USD,validUnique}} amount = 25.00,\qquad
\sum_{\mathrm{EUR,validUnique}} amount = 3.00.
\]

Similarly, for a partition/logical unit:

\[
N_{\mathrm{validUnique}}=
\sum_{\mathrm{groups}} count(group)
\]

provided each valid event belongs to **exactly one group**, invalid/quarantined rows are excluded, the same snapshot/policy applies, and there are no flatMap/join fanout/hopping window operations emitting multiple outputs per event.

Reconciliation must check **event IDs, group keys, amounts, and source snapshots**, not just the grand total. A dropped event and a duplicated event of the same amount can leave the total matching while the result is wrong.

### 20.2. Test Logic Independently of Performance

Unit tests verify equals/hashCode, GroupKey, duplicates/conflicts, sum/count, ordering, and mutable/immutable contracts. Load tests must measure throughput, allocation rate, heap/GC, group cardinality, hot keys, and tail latency. A HashMap that is logically correct on 10 records can still OOM on 10 million distinct keys.

## 21. Design Exercise: Choosing Collections for a Commercial Pipeline

A DATA_PROCESSING system must process:

~~~text
Kafka payments + CSV history + Orders CDC
    -> parse / normalize
    -> dedup event ID
    -> join with Orders
    -> group revenue by customer/currency/businessDate
    -> publish reports and update DB
~~~

Assume:

- CSV has 10 million rows; Kafka emits 8,000 events/s.
- Events can replay after crashes; conflicting payloads with duplicate eventIds also occur.
- One customer accounts for 60% of input; there are many distinct customerIds.
- Orders receive update revisions out of order.
- One order can have multiple payments.
- Reporting requires USD/EUR, event-time windows, and corrections.
- Workers can scale from 4→8 nodes; sink DB is rate-limited.
- Financial results must not drop or double-count; source retention is bounded.

**Requirements:**

1. Choose `List/Set/Map` for each step and explain when **not to retain in RAM**.
2. Define `Payment`, `EventKey`, `GroupKey`, and `Summary` as Java records.
3. Define dedup by `(sourceSystem,eventId)` with conflict detection.
4. Why cannot `HashSet<Payment>` replace `Map<EventKey,Payment>`?
5. Design a latest-by-orderId Map with revision and conflict policies.
6. Which values must a one-to-many join retain? Assess fanout risk.
7. When should you keep only `(sum,count)` per group instead of `List<Payment>`?
8. For partial counts/sums per key, prove merge correctness; how should AVG merge?
9. Choose a Collection type for the list of distinct currencies in encounter order.
10. For a report sorted by customerId, use TreeMap or List.sort, and why?
11. Calculate memory budget when K approaches N, or a hot key takes 60% of input.
12. Design bounded source batches/queues/inflight limits when the sink is slow.
13. If a worker crashes after DB commit before Kafka checkpoint, is an in-RAM Set sufficient to prevent duplicates?
14. When changing the number of partitions, how must per-key Map state be migrated?
15. Distinguish window state TTL from dedup replay retention.
16. Build unit tests, fault injection, and dashboards based on the table in section 20.

### 21.1. Extended Java Exercises

Starting from `CollectionsPipelineExample` and `LatestByKeyExample`:

1. Add `sourceSystem` to Payment; use a composite `EventKey` for deduplication.
2. Add a duplicate e2 with a different amount and verify a conflict exception is thrown.
3. Try `HashSet<Payment>` to explain why conflicts by eventId go undetected.
4. Switch `LinkedHashMap` to `HashMap`; verify aggregate results do not depend on iteration order.
5. Use `TreeMap<GroupKey,Summary>` with a full-field comparator and verify sorted output.
6. Try `Collectors.groupingBy` and measure memory as N/K grow.
7. Convert from group-to-list to incremental summary and measure heap.
8. Add optional `eventTime` and source revision; determine latest using a comparator with tie-breaker.
9. Shuffle source input order; latest results must remain identical by revision.
10. Compute distinct count with a Set and explain when an external exact store is required.
11. Test 10,000 keys and one hot key to measure skew.
12. Add cancellation/interruption to the batch loop, ensuring readers close and checkpoints do not advance early.
13. Simulate replay after restart and a mock durable ledger to observe Set limitations.
14. Reconcile per-currency summaries against an authoritative baseline.

## 22. Pre-Implementation Checklist for Choosing List, Set, and Map

- [ ] Clearly identify the unit: input occurrence, business event, key, or output revision.
- [ ] Know whether the operation requires **retaining duplicates**, **uniqueness**, **lookup**, **grouping**, or **sorting**.
- [ ] Choose the interface by contract first, then the implementation by order/complexity/resources.
- [ ] For List, distinguish source encounter order from business event-time order.
- [ ] For Set, define uniqueness using the exact canonical key and equality semantics.
- [ ] For Map, define the duplicate key policy: reject, merge, latest, or conflict.
- [ ] Never use mutable objects affecting equals/hashCode as hash keys.
- [ ] Comparators for TreeSet/TreeMap must not drop valid elements or keys.
- [ ] Null/blank IDs, Unicode, case, and composite keys have explicit policies.
- [ ] Never rely on HashSet/HashMap iteration order for ordered output.
- [ ] Know that Stream.toList is unmodifiable and List.copyOf is only a shallow snapshot of elements.
- [ ] Never use toMap without merge when duplicates are valid; never silently ignore conflicts.
- [ ] Use group-to-list only when all rows are genuinely needed.
- [ ] For count/sum/avg, choose Summary merges with sound math.
- [ ] Estimate N, K, group size, payload bytes, heap/state budget, and inflight limits.
- [ ] Batches use streams/cursors and bounded batches; do not readAllLines very large files.
- [ ] Streaming defines appropriate state TTL/watermarks/late data/dedup horizons.
- [ ] Parallel streams do not arbitrarily mutate shared HashMap/ArrayList.
- [ ] ConcurrentHashMap is not treated as a multi-key transaction.
- [ ] Distributed Map/Set is local state unless accompanied by repartitioning/merging/checkpointing.
- [ ] Ensure idempotency when sources replay and sink effects have already committed.
- [ ] Have revision guards for latest-by-key and corrections for prior groups.
- [ ] Track metrics for cardinality, memory, skew, retries, duplicates/conflicts, and source lag.
- [ ] Run unit tests covering equals, ordering, duplicates, nulls, scale, and concurrency.
- [ ] Reconcile by event identity, group key, and currency—not grand totals alone.
- [ ] Do not assume choosing the right Collection fully solves recovery or transactions.

**Conclusion:** Choosing **`List`, `Set`, and `Map` by data operation** is a decision about **which unit to retain and which invariants to protect**. `List` fits occurrence sequences and order; `Set` fits membership and distinctness; `Map` fits indexing, keyed state, grouping, and aggregation. `ArrayList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `HashMap`, `LinkedHashMap`, `TreeMap`, and `ConcurrentHashMap` add properties of ordering, speed, and concurrency, yet do not by themselves solve RAM limits, replays, or durable commits. In DATA_PROCESSING, choosing the right Collection must go hand in hand with **canonical keys, proper equality and comparators, bounded state/batches, well-contracted Stream APIs, checkpoints/idempotency, and reconciliation** so batch, streaming, or distributed pipelines produce trustworthy results.

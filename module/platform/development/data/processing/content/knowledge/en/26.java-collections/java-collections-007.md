# Comparing Collection Copying vs. Using Views or Shared References

## 1. Why Can the Same Collection Produce Two Different Processing Results?

In **DATA_PROCESSING**, we design pipelines that read, normalize, filter, transform, group, join, and aggregate using **Java Collections and the Stream API**. Input data typically passes through multiple steps: a reader builds a `List<Order>`, a normalizer reads and cleans it, a filter picks qualifying orders, an aggregator builds `Map<GroupKey, Totals>`, and finally a publisher writes results to a sink.

If multiple stages hold a reference to the same mutable collection, the outcome depends on **who updates first and who reads later**. Example:

~~~java
List<String> orders = new ArrayList<>(List.of("O01", "O02"));
List<String> anotherName = orders;
anotherName.add("O03");

System.out.println(orders); // [O01, O02, O03]
~~~

`anotherName` does not contain copied data. It is merely **another name for the exact same List object**. If the reader reuses or clears the list while the aggregator still holds that reference, the aggregator may compute over an unexpectedly altered input set.

Conversely, copying every collection at every step can burn substantial **RAM, allocations, copy time, and GC**. Views avoid copying, yet you must understand **how tightly they remain coupled to the backing collection**.

This lesson distinguishes three fundamental mechanisms:

1. **Shared reference (alias):** multiple variables or components point to the same object.
2. **Copy (structural snapshot):** creates an independent container at a given point in time; **elements may still share references**.
3. **View/backed wrapper:** creates an object representing or restricting operations over **data stored elsewhere**, normally reflecting changes in the backing collection.

This is a design topic covering **ownership, state, batch, streaming, distributed execution, and result correctness**, not merely choosing between `new ArrayList<>(...)` and `List.copyOf(...)` syntax.

### 1.1. Business Scenario

A batch job must compute regional revenue from an order snapshot at a source cut. Suppose the reader emits `List<Order>` and then reuses that list to load the next batch:

~~~text
Reader creates batch A List
        |
        +--> Aggregator receives reference
        |
        +--> Reader.clear() then addAll(batch B)
                  |
                  +--> Aggregator still holds the old list
~~~

If the aggregator has not finished reading batch A, upon access it may observe batch B's data or an empty list. This bug differs from filtering/grouping bugs: **the input mutated because the container was shared**.

**Goal:** establish clearly who owns a collection, when an independent snapshot is required, when a view is helpful, and the conditions for safe reading/writing.

## 2. Four Concepts to Keep Separate

### 2.1. Objects, Reference Variables, and Identity

In Java:

~~~java
List<String> a = new ArrayList<>(List.of("X", "Y"));
List<String> b = a;
List<String> c = new ArrayList<>(a);

System.out.println(a == b);      // true: same object
System.out.println(a == c);      // false: different container
System.out.println(a.equals(c)); // true: current contents equal
~~~

`==` compares object reference identity. `equals` on standard `List`s compares ordered contents. Two containers having **the same contents** does not mean they share **the same owner** or react identically when mutation occurs.

### 2.2. Mutable vs. Unmodifiable

- **Mutable collection:** provides permitted container modification methods, such as `ArrayList.add` or `HashMap.put`.
- **Unmodifiable collection/view:** forbids callers from modifying through that reference; mutating methods typically throw `UnsupportedOperationException`.
- **Deeply immutable data:** container, elements, and nested objects alike cannot be observed changing after publication.

**Unmodifiable does not imply deeply immutable.** A read-only view can still reflect updates from the backing list's owner, and a list snapshot can still hold **mutable elements**.

### 2.3. Shallow Copy vs. Deep Copy

**Shallow copy** creates a new container while copying **element references**, without cloning the entire object graph.

~~~java
List<StringBuilder> source = new ArrayList<>();
source.add(new StringBuilder("A"));

List<StringBuilder> copy = new ArrayList<>(source);
copy.add(new StringBuilder("B")); // Does not add B to source.
copy.get(0).append("!");          // Mutates source[0] element.
~~~

Here `source`'s structure is independent of `copy`, yet `source.get(0) == copy.get(0)` is `true`. **Deep copy** clones nested values according to an explicit policy, typically requiring copy constructors, mapping to immutable data, controlled serialization, or dedicated cloning.

`new ArrayList<>(source)`, `List.copyOf(source)`, `new HashMap<>(source)`, and `Map.copyOf(source)` **none of them automatically deep-copy elements or values**.

### 2.4. Backed View Differs from Snapshot

Example:

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.set(0, "X");

System.out.println(view);     // [X, B]: reflects backing list
System.out.println(snapshot); // [A, B]: structurally detached
~~~

`view.set(0,"Y")` is blocked, yet `source`'s owner can still alter the contents observed through `view`. `snapshot` is **a separate snapshot of the structure and element references at creation time**. If elements are shared mutable objects, that snapshot is not deeply immutable.

## 3. Comparison Table of Common Java 17 APIs

| Usage | Copies Container? | Sees Source Mutations? | Modifiable via Result? | Key Notes |
| --- | --- | --- | --- | --- |
| `List<T> alias = source` | No | Yes, same object | Depends on source | Two variables, one collection |
| `new ArrayList<>(source)` | Yes, shallow | **No** for post-copy source structural changes | Yes | Mutable elements may still be shared |
| `List.copyOf(source)` | Produces unmodifiable result independent of mutable source structural changes | Does not reflect post-copy structural changes | No | Rejects `null`; shallow; may reuse unmodifiable input |
| `Collections.unmodifiableList(source)` | Does not snapshot structure; creates wrapper | **Yes** | Not via wrapper | Live backed read-only view |
| `source.subList(from,to)` | No, backed view | Yes within valid edits | Yes if backing list supports | Structural edits outside view can invalidate view |
| `Arrays.asList(array)` | Does not copy array | Yes: array changes show in list | `set` allowed; `add/remove` disallowed | Fixed-size list backed by array |
| `List.of(elements...)` | Creates unmodifiable list from elements | No mutable backing List | No | Rejects `null`; elements can still be mutable |
| `stream.toList()` (Java 16+) | Produces terminal list result | Not a live view of source collection | No | Unmodifiable; no mutable list promised |
| `Collectors.toList()` | Creates list via collector | Not a live view of source collection | **Not guaranteed by API** | Do not rely on concrete `ArrayList` |
| `Map<K,V> alias = source` | No | Yes | Depends on source | Shared map |
| `new HashMap<>(source)` | Yes, shallow | No for post-copy mapping changes | Yes | Mutable values remain shared |
| `Map.copyOf(source)` | Produces unmodifiable result detached from mutable source mappings | No for post-copy mappings | No | Rejects `null` key/value; no guaranteed order |
| `Collections.unmodifiableMap(source)` | Wrapper | Yes | Not via wrapper | Current mappings change with source |
| `source.keySet()/values()/entrySet()` | No, backed views | Yes | Some ops mutate map | Removing via `keySet` or `entrySet` removes entry from map |
| `Collections.unmodifiableMap(new HashMap<>(source))` | Copies then wraps | No for old source mapping mutations | No | Structural snapshot, still shallow |
| `Set.copyOf(source)` | Creates unmodifiable result set | No for mutable source structural mutations | No | Rejects `null`; order not promised |

**Regarding identity:** `List.copyOf` or `Map.copyOf` may **reuse** an input collection that is already unmodifiable. Never rely on `copy == source` or `copy != source` as a contract. What matters is **mutation and ownership semantics**.

**Regarding null:** `new ArrayList<>(...)` can hold `null` if the source does; `List.copyOf` and `List.of` reject `null`. `Map.copyOf` rejects `null` keys or values. Switching copy APIs can cause a previously null-accepting pipeline to throw, which is a **data contract change**.

## 4. Shared References: Fast, Yet Requires Clear Ownership

### 4.1. Minimal Overhead

~~~java
List<Order> ordersForFilter = inputOrders;
List<Order> ordersForAudit = inputOrders;
~~~

Neither elements nor containers are copied. Benefits are fewer allocations and avoiding an `O(n)` copy scan. However, filter and audit both see every mutation to `inputOrders`.

### 4.2. Why Does the Ownership Contract Matter?

If one pipeline step is permitted to call `sort`, `removeIf`, or `clear`:

~~~java
List<String> source = new ArrayList<>(
        List.of("O03", "O01", "O02"));
List<String> alias = source;

alias.sort(String::compareTo);
System.out.println(source); // [O01, O02, O03]
~~~

A downstream step may assume the input still follows source order. In **first/last** operations by source order, this picks the wrong record. If `removeIf` runs in place, an audit step loses the chance to inspect filtered rows.

### 4.3. When Is a Shared Reference Reasonable?

- There is a **single owner**, and no component holds references across ownership boundaries.
- The collection is constructed once and **no further observable mutation occurs**.
- The pipeline runs sequentially with steps contracted to allow in-place modification.
- The dataset is treated as read-only and safely published to other readers.
- Profiling proves copying incurs significant cost while correctness remains guarded.

**Never infer thread safety just because multiple threads “only read.”** If one thread still mutates the collection without proper synchronization, readers can observe inconsistent state. An unmodifiable wrapper adds zero synchronization.

## 5. Structural Copying: Creating Isolated Responsibility Zones

### 5.1. Mutable Copy for Independent Processing

~~~java
List<Order> privateWork = new ArrayList<>(sourceOrders);
privateWork.sort(Comparator.comparing(Order::id));
privateWork.removeIf(o -> o.amountCents() == 0L);
~~~

Assuming `sourceOrders` is not mutated concurrently during copying, sorting/filtering `privateWork` does not alter `sourceOrders`'s structure. However, both lists still point to the same `Order` instances.

**When elements are Java `record`s containing only immutable values** like `String`, `long`, and `Instant`, a shallow copy typically suffices to protect observable element values. If a record contains mutable `List` or `byte[]` fields, defensive-copy those fields too.

### 5.2. Unmodifiable Snapshot for Cross-Stage Handoff

~~~java
List<Order> handoff = List.copyOf(sourceOrders);
// producer may mutate sourceOrders structure afterward;
// handoff does not reflect source additions/removals/replacements.
~~~

This works well when a worker emits a **closed batch** to a downstream stage, preventing downstream from adding/removing and shielding it from producer list reuse. Condition: elements or DTOs **hold no shared mutable state** if deep immutability is needed.

`List.copyOf` is not a transaction capturing state under **concurrent mutation**. If one thread mutates the list while another copies without synchronization, behavior/exceptions are undefined under thread-safety contracts. Lock down a **cut/lock/immutable handoff** before copying.

### 5.3. A Mutable Shallow Copy Can Be Cheaper and More Convenient

If the downstream stage must sort, add, or remove:

~~~java
List<Order> mutableBatch = new ArrayList<>(sourceOrders);
mutableBatch.sort(Comparator.comparing(Order::region));
~~~

`List.copyOf(sourceOrders)` forbids `sort`; it throws `UnsupportedOperationException` when algorithms try to mutate it. Avoid repeatedly converting unmodifiable lists back into mutable copies at every step if ownership design can hand off a single mutable working collection.

### 5.4. Map Copies Do Not Automatically Preserve Order or Nested Mappings

~~~java
Map<GroupKey, Totals> copy = new HashMap<>(currentTotals);
Map<GroupKey, Totals> readonlySnapshot =
        Map.copyOf(currentTotals);
~~~

Both maps isolate top-level mappings from later mutations to `currentTotals`. Yet `Map.copyOf` **does not guarantee iteration order**. If deterministic output order is needed, sort by comparator or copy with `LinkedHashMap` and wrap:

~~~java
Map<String, Long> ordered =
        Collections.unmodifiableMap(
                new LinkedHashMap<>(sourceMap));
~~~

This remains a **shallow copy**. If `sourceMap` holds mutable `List<Order>` values, copy the values according to your policy.

## 6. Views: Memory-Efficient, Tightly Coupled to Backing

### 6.1. `Collections.unmodifiableList` Is a Backed Read-Only View

~~~java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view =
        Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]

view.add("D"); // UnsupportedOperationException
~~~

The wrapper guards the **view** API without blocking `source`'s owner. To freeze published contents, copy first:

~~~java
List<String> snapshot =
        Collections.unmodifiableList(
                new ArrayList<>(source));
~~~

Or use `List.copyOf(source)` when null and element policies allow.

### 6.2. `subList` Is a Window into the Original List

~~~java
List<String> source =
        new ArrayList<>(List.of("A", "B", "C", "D"));
List<String> middle = source.subList(1, 3);

middle.set(0, "X");
System.out.println(source); // [A, X, C, D]

middle.remove(1);
System.out.println(source); // [A, X, D]
~~~

`middle` does not copy `B,C`. Valid modifications **through subList itself** reflect directly in `source`, including structural changes.

**Critical warning:** if the backing list undergoes **structural modification outside the view** after creating subList, view semantics become **undefined**; `ArrayList` often throws `ConcurrentModificationException`, yet never rely on it as a synchronization or complete error-detection mechanism.

To keep a stable slice after the reader reuses the list:

~~~java
List<String> detached =
        List.copyOf(source.subList(1, 3));
~~~

`detached` is structurally independent (when copied from a stable mutable source) and does not hold the old backing container alive to access the slice. However, **mutable elements** remain shared without deep copying.

### 6.3. Memory Retention of Views

A tiny `subList` can keep a massive backing `ArrayList` alive. Suppose you keep 10 elements from a million-element list and drop the reference to the big list; if `subList` still references the backing list, the JVM cannot reclaim the huge backing array.

When retaining a small slice long-lived, **copying the small slice** is usually better for memory retention:

~~~java
List<Order> tenRows =
        new ArrayList<>(largeBatch.subList(from, to));
~~~

Copy cost scales only with the slice size, not the original list size. Measure actual heap with your workload and implementation.

### 6.4. `Arrays.asList` Is a Fixed-Size View

~~~java
String[] array = {"A", "B"};
List<String> fixed = Arrays.asList(array);

array[0] = "X";
System.out.println(fixed.get(0)); // X

fixed.set(1, "Y");
System.out.println(array[1]); // Y

fixed.add("C"); // UnsupportedOperationException
~~~

`Arrays.asList` **does not copy the array** and is **not a fully immutable list**: `set` is allowed while `add/remove` (resizing) are not. Be careful when wrapping an array reused by another library.

### 6.5. `Map.keySet()`, `values()`, `entrySet()` Are Live Views

~~~java
Map<String, Long> totals = new HashMap<>();
totals.put("HCM", 100L);
totals.put("HN", 200L);

Set<String> keys = totals.keySet();
totals.put("DN", 300L);
// keys now contains DN.

keys.remove("HN");
// totals also loses the HN mapping.
~~~

`keySet()` is not a copy of the key set. Deleting through the view normally **deletes the underlying mapping**; `values()` and `entrySet()` are likewise live-backed by the map with implementation-defined modification support. To get a detached key set:

~~~java
Set<String> stableKeys = Set.copyOf(totals.keySet());
~~~

With `Set.copyOf`, iteration order is unguaranteed. When a fixed order is needed, use `TreeSet` with a comparator or build an explicitly ordered snapshot.

### 6.6. Fail-Fast Iterators Are Not Locking Mechanisms

An iterator on `ArrayList`/`HashMap` can catch external structural modification via `ConcurrentModificationException`, yet detection is **best-effort** and must never be relied on to guarantee thread safety. To read a snapshot, copy under proper synchronization; to update concurrently, pick appropriate structures and ownership protocols.


## 7. Shallow Copies, Mutable Elements, and Multi-Level Immutability

### 7.1. A List With Locked Add/Remove Can Still Have Mutating Elements

~~~java
List<StringBuilder> source =
        new ArrayList<>(List.of(new StringBuilder("HCM")));
List<StringBuilder> snapshot = List.copyOf(source);

source.get(0).append("-UPDATED");
System.out.println(snapshot.get(0)); // HCM-UPDATED
~~~

`List.copyOf` does not clone `StringBuilder`. It keeps a **reference to the same element object**. Hence there are two independent concepts:

- **Structural snapshot:** the list of elements and order of **references** do not change from mutating the backing container after copying.
- **Value snapshot:** all business values observable through the elements also never change.

To protect order revenue, copying `List<MutableOrder>` alone is insufficient if `MutableOrder.amount` still exposes a setter.

### 7.2. Records Do Not Automatically Make Nested Graphs Immutable

~~~java
record Batch(List<String> orderIds) {}

List<String> ids = new ArrayList<>(List.of("O01"));
Batch unsafe = new Batch(ids);

ids.add("O02");
System.out.println(unsafe.orderIds()); // [O01, O02]
~~~

`Batch` is a `record`, yet `orderIds` still holds a mutable reference. Write a defensive copy in the compact constructor:

~~~java
record Batch(List<String> orderIds) {
    public Batch {
        orderIds = List.copyOf(orderIds);
    }
}

List<String> ids = new ArrayList<>(List.of("O01"));
Batch safe = new Batch(ids);
ids.add("O02");

System.out.println(safe.orderIds()); // [O01]
~~~

Here `String` is immutable, so copying the structure suffices for a list of IDs. For `List<MutableOrder>`, convert to immutable DTOs/records or copy each element.

### 7.3. Nested Collections: One Layer of Copying Is Not Enough

~~~java
List<List<String>> source = new ArrayList<>();
List<String> inner = new ArrayList<>(List.of("O01"));
source.add(inner);

List<List<String>> shallow = List.copyOf(source);
List<List<String>> detached = source.stream()
        .map(List::copyOf)
        .toList();

inner.add("O02");

System.out.println(shallow.get(0));  // [O01, O02]
System.out.println(detached.get(0)); // [O01]
~~~

`shallow` freezes only the **outer list**. `detached` creates an unmodifiable copy of each inner list, and terminal `toList()` creates an unmodifiable outer list. That suffices for `List<List<String>>` when every `String` is immutable. With deeper mutable objects, determine the exact copy depth needed.

### 7.4. Deep-Copy Policy Must Come from Business Semantics

Java has no universal `deepCopy()` for arbitrary object graphs. For processed data:

1. **Identify fields permitted to mutate:** `amountCents`, `region`, revision metadata, timestamps...
2. **Identify fields that must not be shared:** collections, arrays, mutable builders, map values.
3. **Convert to immutable value types where possible:** Java records with primitives/String/Instant/immutable BigDecimal.
4. **Copy nested structures at ownership boundaries.**
5. **Preserve identity intentionally** when semantics genuinely call for a shared handle; never clone state handles governed by separate update protocols.

Incomplete copying can cause subtler bugs than not copying at all: a reviewer sees `List.copyOf` and assumes all data is “frozen,” while `MutableOrder` inside is still mutated by another worker.

## 8. Distinguishing Data Snapshots, Data Views, and Stream Pipelines

### 8.1. `stream().toList()` Is a Terminal Result, Not a Live View

~~~java
List<Integer> source =
        new ArrayList<>(List.of(1, 2, 3));

List<Integer> even = source.stream()
        .filter(x -> x % 2 == 0)
        .toList();

source.add(4);
System.out.println(even); // [2]
~~~

Once terminal `toList()` runs, `even` is a **materialized unmodifiable list** in this context and does not track later `add` calls on `source`. `toList()` does not deep-copy elements if they are mutable objects.

`Collectors.toList()` makes no API guarantee that the result is mutable, serializable, or a specific implementation. If an explicitly mutable `ArrayList` is desired:

~~~java
List<Integer> working = source.stream()
        .filter(x -> x % 2 == 0)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

Java 17 requires importing `java.util.stream.Collectors` for the `collect(...)` example.

### 8.2. Streams Are Lazy; Do Not Use Mutation as a Hidden Variable

~~~java
Stream<Order> pending = orders.stream()
        .filter(order -> order.amountCents() > 0);
// No terminal operation here yet.
~~~

If another thread or stage mutates the collection before or while the stream runs, do not assume the pipeline processes a single snapshot. Lock down input data or use a source with clear concurrency contracts.

Performing side effects from `peek()`, `map()`, or `forEach()` that modify the source collection violates the Stream API's non-interference assumption. In particular, `parallelStream()` does not create a snapshot and **does not** make `ArrayList` thread-safe.

### 8.3. Stream Output Order and Reproducibility

`List.copyOf` does not enforce a comparator or business order; it preserves the input collection's order at creation time for `List`, yet input order may already have been altered by `sort` or earlier merges.

For **first/last**, top-K tie-breaking, window boundaries, or deterministic file exports, lock down a **comparator/tie-breaker**. Structural copying preserves whatever order **already existed**, without making that order business-valid.

### 8.4. Map Views in Streams

~~~java
Map<String, Long> totals = new HashMap<>();
totals.put("HCM", 100L);
totals.put("HN", 200L);

Set<String> liveKeys = totals.keySet();
List<String> namesNow = totals.keySet().stream()
        .sorted()
        .toList();
~~~

- `liveKeys` remains a view backed by the map.
- `namesNow` materialized into a sorted unmodifiable list at that moment.
- If the map mutates concurrently while the terminal operation reads, `HashMap` offers no consistent-snapshot guarantee.

Use `new HashMap<>(totals)`/`Map.copyOf(totals)` **at a consistent boundary**, rather than using them to “rescue” an unsynchronized mutating map.

## 9. Complete Java 17 Example: Verifying Alias, Shallow Copy, View, and Snapshot

The following program uses no external libraries. It simulates a reader creating an order batch, multiple consumers holding references, and the reader mutating the list. It also demonstrates `subList`, `Map.keySet`, `Arrays.asList`, and nested mutable values.

**Example constraint:** `Order` is a record holding `String` and `long`, with no mutable parts. Therefore once `List<Order>` is structurally copied, `Order` values cannot mutate internally afterward. The program demonstrates behavior **on one JVM and one thread**; it does not prove concurrent snapshot correctness or distributed checkpointing.

### 9.1. Standalone Runnable Code

~~~java
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;

public final class CollectionOwnershipExample {
    private CollectionOwnershipExample() {}

    public record Order(
            String orderId, String region, long amountCents) {
        public Order {
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(region, "region");
            if (amountCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
        }
    }

    public record OrderBatch(
            String sourceCut, List<Order> rows) {
        public OrderBatch {
            Objects.requireNonNull(sourceCut, "sourceCut");
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ArrayList<Order> source = new ArrayList<>(List.of(
                new Order("O01", "HCM", 100),
                new Order("O02", "HN", 200),
                new Order("O03", "HCM", 300)));

        List<Order> alias = source;
        List<Order> shallow = new ArrayList<>(source);
        List<Order> snapshot = List.copyOf(source);
        List<Order> readOnlyView =
                Collections.unmodifiableList(source);
        List<Order> slice = source.subList(0, 2);

        // Replace one element in the backing collection.
        source.set(0, new Order("O01", "DN", 150));

        check(alias.get(0).amountCents() == 150,
                "Alias did not see mutation");
        check(readOnlyView.get(0).amountCents() == 150,
                "Unmodifiable view did not see mutation");
        check(slice.get(0).amountCents() == 150,
                "SubList did not see backing set()");
        check(shallow.get(0).amountCents() == 100,
                "Shallow list copy changed unexpectedly");
        check(snapshot.get(0).amountCents() == 100,
                "Immutable list snapshot changed");

        // Writing through subList directly modifies the backing list.
        slice.set(1, new Order("O02", "HCM", 220));
        check(source.get(1).amountCents() == 220,
                "subList set() did not update parent");

        List<Order> detachedSlice = List.copyOf(slice);

        // Use slice only before structurally modifying source.
        source.add(new Order("O04", "DN", 400));
        check(detachedSlice.size() == 2
                        && detachedSlice.get(1)
                                .amountCents() == 220,
                "Detached subList did not stay stable");
        check(readOnlyView.size() == 4,
                "Backed view did not reflect add");

        boolean readOnlyRejected = false;
        try {
            readOnlyView.add(new Order("INVALID", "HN", 1));
        } catch (UnsupportedOperationException expected) {
            readOnlyRejected = true;
        }
        check(readOnlyRejected,
                "Unmodifiable view allowed add");

        // Compact record defensive copy: reader can clear
        // source, yet the handed-off batch keeps its rows.
        OrderBatch handoff = new OrderBatch("cut-001", source);
        AtomicReference<OrderBatch> published =
                new AtomicReference<>(handoff);
        source.clear();

        check(readOnlyView.isEmpty(),
                "View did not reflect source.clear()");
        check(published.get().rows().size() == 4,
                "Handoff lost rows after source.clear()");

        Map<String, Long> byRegion = new TreeMap<>();
        for (Order order : published.get().rows()) {
            byRegion.merge(
                    order.region(),
                    order.amountCents(),
                    Math::addExact);
        }
        check(byRegion.equals(Map.of(
                "DN", 550L,
                "HCM", 520L)), "Unexpected regional sum");

        // Map views are backed by the underlying map.
        Map<String, Long> totals = new LinkedHashMap<>();
        totals.put("HCM", 100L);
        totals.put("HN", 200L);

        Map<String, Long> mapCopy =
                new LinkedHashMap<>(totals);
        Map<String, Long> mapSnapshot =
                Map.copyOf(totals);
        Map<String, Long> mapReadOnlyView =
                Collections.unmodifiableMap(totals);
        Set<String> keyView = totals.keySet();

        totals.put("DN", 300L);
        check(mapReadOnlyView.containsKey("DN"),
                "UnmodifiableMap did not reflect backing put");
        check(!mapCopy.containsKey("DN")
                        && !mapSnapshot.containsKey("DN"),
                "Map copies changed after source mutation");

        keyView.remove("HN");
        check(!totals.containsKey("HN")
                        && mapCopy.containsKey("HN")
                        && mapSnapshot.containsKey("HN"),
                "keySet() did not behave as backed view");

        // Arrays.asList is a fixed-size backed list, not
        // a snapshot of the array.
        String[] rawArray = {"A", "B"};
        List<String> fixed = Arrays.asList(rawArray);
        fixed.set(0, "X");
        check("X".equals(rawArray[0]),
                "Arrays.asList did not write to array");

        boolean addRejected = false;
        try {
            fixed.add("C");
        } catch (UnsupportedOperationException expected) {
            addRejected = true;
        }
        check(addRejected,
                "Arrays.asList allowed size change");

        // Outer List.copyOf still shares mutable inner lists.
        List<List<String>> nested = new ArrayList<>();
        nested.add(new ArrayList<>(List.of("v1")));

        List<List<String>> shallowOuter = List.copyOf(nested);
        List<List<String>> detachedNested = nested.stream()
                .map(List::copyOf)
                .toList();

        nested.get(0).add("v2");
        check(shallowOuter.get(0).size() == 2,
                "Shallow snapshot did not share child");
        check(detachedNested.get(0).size() == 1,
                "Nested copy still shared mutable child");

        boolean nullRejected = false;
        try {
            List.copyOf(Arrays.asList("ok", null));
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "List.copyOf accepted null");

        System.out.println("ALIAS_UPDATED=true");
        System.out.println("BACKED_VIEW_UPDATED=true");
        System.out.println("SHALLOW_COPY_STABLE=true");
        System.out.println("LIST_SNAPSHOT_STABLE=true");
        System.out.println("SUBLIST_WRITES_PARENT=true");
        System.out.println("DETACHED_SUBLIST_STABLE=true");
        System.out.println("VIEW_FOLLOWS_CLEAR=true");
        System.out.println("BATCH_SURVIVES_CLEAR=true");
        System.out.println("MAP_KEY_VIEW_REMOVES_PARENT=true");
        System.out.println("MAP_COPIES_STABLE=true");
        System.out.println("ARRAY_VIEW_WRITES_ARRAY=true");
        System.out.println("NESTED_SHALLOW_SHARES_CHILD=true");
        System.out.println("NESTED_COPY_STABLE=true");
        System.out.println("UNMODIFIABLE_REJECTS_ADD=true");
        System.out.println("NULL_REJECTED_BY_COPYOF=true");
        System.out.println("BATCH_SUM_BY_REGION=" + byRegion);
        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.2. Expected Output

~~~text
ALIAS_UPDATED=true
BACKED_VIEW_UPDATED=true
SHALLOW_COPY_STABLE=true
LIST_SNAPSHOT_STABLE=true
SUBLIST_WRITES_PARENT=true
DETACHED_SUBLIST_STABLE=true
VIEW_FOLLOWS_CLEAR=true
BATCH_SURVIVES_CLEAR=true
MAP_KEY_VIEW_REMOVES_PARENT=true
MAP_COPIES_STABLE=true
ARRAY_VIEW_WRITES_ARRAY=true
NESTED_SHALLOW_SHARES_CHILD=true
NESTED_COPY_STABLE=true
UNMODIFIABLE_REJECTS_ADD=true
NULL_REJECTED_BY_COPYOF=true
BATCH_SUM_BY_REGION={DN=550, HCM=520}
CHECKS=PASS
~~~

### 9.3. Why Is Operation Order So Important in the Example?

1. First we call `source.set`, which **does not change size**. `subList` still has valid backing to observe `set`.
2. `slice.set` updates the second element, immediately reflecting in `source`.
3. We create `detachedSlice` **before** calling `source.add`. After structural modification outside subList, the program **stops touching slice** because no stable semantics remain to rely on.
4. `readOnlyView` stays coupled to source, so it reflects both `add` and `clear`.
5. `OrderBatch` uses `List.copyOf` in its constructor; paired with immutable-field `Order` records, it protects both structure and business values in this example.
6. `AtomicReference<OrderBatch>` illustrates publishing **a reference to a closed batch** in-JVM. Do not mistake it for a checkpoint or distributed commit.
7. On maps, `keySet.remove("HN")` removes HN from the backing map, while both earlier copies retain HN.
8. Copying the outer list leaves mutable inner lists shared; copy at every level that needs protection.

### 9.4. Limits Not Solved by This Code

- No concurrent mutation occurs during copying; if present, synchronize or use a consistent snapshot mechanism.
- No heap benchmarks, network serialization, source offsets, or sink commits.
- `OrderBatch` snapshots whatever records are given; it does not prove the input source cut covers all partitions or deduplicates events.
- `AtomicReference` gives atomic get/set on a single reference, not atomic co-commits of other side effects or sink writes.
- Fields in `Order` are immutable in the example. Changing `String region` to `StringBuilder region` without copying breaks that assumption.
- `Map.copyOf` does not guarantee iteration order; deterministic output requires sorting by comparator.
- `Math.addExact` guards `long` sums from overflow; production math must still enforce currencies, scales, and proper source/dedup/revision logic.


## 10. Ownership Boundaries in DATA_PROCESSING Pipelines

**Ownership** answers: which component is allowed to modify a collection, and when does that right pass to another component? Without explicit ownership, an “input” list becomes hidden state shared across operators.

### 10.1. Safe Handoff

~~~mermaid
flowchart LR
    A["Reader owns mutable batch"] --> B["Validate/normalize"]
    B --> C["Lock source cut and valid data"]
    C --> D["Defensive copy or transfer ownership"]
    D --> E["Immutable batch DTO"]
    E --> F["Filter/aggregate"]
    F --> G["Snapshot group totals"]
    G --> H["Quality gate / publication"]
~~~

Two strategies exist:

**Zero-copy ownership transfer:** the reader hands a mutable list to the consumer and **promises never to touch it again**. The consumer becomes the new owner; works well when buffers move outright without object-pool reuse. Ownership rules must be crystal clear, especially when asynchronous.

**Copy on handoff:** the reader retains reuse rights over its list, and the consumer receives an independent `List.copyOf` or `new ArrayList<>`. Pick an unmodifiable list for read-only consumers, or a mutable copy if the consumer needs in-place sort/remove.

### 10.2. Short-Lived Views

`subList` makes sense for synchronous work within a single owner's scope:

~~~java
List<Order> part =
        batch.subList(fromInclusive, toExclusive);
processImmediately(part);
// Do not structurally mutate batch outside part.
~~~

If `processImmediately` retains the reference for asynchronous processing, manage backing lifetime. When placing into a queue, typically do:

~~~java
List<Order> detached = List.copyOf(
        batch.subList(fromInclusive, toExclusive));
boundedQueue.put(detached);
~~~

`detached` is structurally independent when copied from a stable mutable source. `Order` must be immutable in processed fields, and the queue needs proper capacity/backpressure.

### 10.3. Writing Explicit API Contracts

| API | What to Document |
| --- | --- |
| `readBatch()` | Immutable snapshot or reused buffer? |
| `filter(records)` | Returns a new list or a view? Mutates source? |
| `group(records)` | Retains element references after returning? |
| `getCurrentState()` | Returns backed view, mutable map, or consistent snapshot? |
| `publish(batch)` | May caller mutate batch after calling? |
| `getKeys()` | Detached key set or live `keySet` view? |

A method name like `getOrders()` says nothing about ownership. If a public API returns an internal mutable list, a caller can call `clear()` and wipe component state. If it returns a backed unmodifiable view while docs call it a snapshot, callers may unknowingly read values from **two different points in time**.

### 10.4. Defensive Copy Arrays on Both Input and Output

~~~java
record BinaryValue(byte[] payload) {
    public BinaryValue {
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}
~~~

Copying in the constructor prevents callers from mutating the input array after construction; copying in the accessor prevents callers from mutating the internal array. Copying in only one direction leaves an alias open. The same applies to `Date`, mutable DTOs, nested maps/lists, or arrays inside records.

Without careful boundary rules, blindly copying everything wastes allocations: value objects that are already immutable and cleanly owned can be shared safely with zero new allocations.

## 11. Batch: Copy at the Right Boundaries, Not Every Operator

A batch job can process millions of rows. Each `new ArrayList<>(source)` copies n references. If eight stages needlessly copy a large list, allocation and GC overhead skyrocket while business data stays identical.

### 11.1. Pipeline Model

~~~text
File reader
  -> mutable parsing buffer [owner: reader]
  -> normalized immutable record batch [handoff]
  -> filter/map/summarize [owner: processing stage]
  -> group totals snapshot [handoff]
  -> sink staging + manifest
~~~

At the reader → processor boundary, if the reader reuses its buffer, snapshot or transfer exclusive ownership. Between **sequential operators under the same owner**, you can keep one working list or use the Stream API so intermediate `filter`/`map` calls avoid materializing lists:

~~~java
Map<String, Long> totals = immutableBatch.stream()
        .filter(o -> o.amountCents() > 0)
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.summingLong(Order::amountCents)));
~~~

This example shows pipeline structure only. When revenue can exceed `long` limits, `Collectors.summingLong` has no built-in overflow guard; apply overflow-checked arithmetic, scale/currency rules, and source reconciliation.

### 11.2. Partition Slicing and Memory Retention

Suppose a batch has 1 million elements, yet only 100 need retention for retries:

- `subList(0,100)` keeps the huge backing array alive.
- `new ArrayList<>(batch.subList(0,100))` copies only ~100 references without retaining the huge backing container for that slice.
- If elements hold mutable payloads, copy/serialize payloads per contract so values stay frozen too.

Views save allocation at creation time, yet can raise **retained heap over long lifetimes**. Measure retained memory rather than counting view objects alone.

### 11.3. Retries Require Durable Source Snapshots

If a batch checkpointed `sourceCut=42` while an alias was overwritten by the reader with `sourceCut=43`, a retry runs against the wrong dataset. An immutable in-JVM batch prevents alias bugs, yet **does not create a durable snapshot on databases or object storage**. End-to-end replay still requires manifests, source offsets, and replayable storage.

## 12. Streaming: Keyed State, Watermarks, and Cut-Consistent Snapshots

A streaming operator may maintain:

~~~java
Map<GroupKey, Totals> currentTotals =
        new HashMap<>();
Set<GroupKey> currentKeys = currentTotals.keySet();
~~~

If `currentKeys` is handed to a checkpoint/audit thread while state keeps mutating, that thread observes shifting keys. It is not a consistent checkpoint snapshot.

### 12.1. Copying a Map Does Not Automatically Lock a Transaction

Suppose moving a contribution from HCM to DN:

~~~text
t0: HCM=(10000,2), DN=(0,0)
t1: retract old HCM -> HCM=(6000,1)
t2: apply new DN -> DN=(4000,1)
~~~

If a stage snapshots HCM at t1 and DN at t2, the result mixes incompatible states. Calling `Map.copyOf(currentTotals)` **while an operator is updating multiple keys** does not create a cross-key transaction.

You need a consistent boundary:

1. Use the engine's authoritative checkpoint/barrier.
2. Pause mutations while snapshotting all required state under a lock/exclusive owner.
3. Use MVCC/consistent snapshots supported by the state backend.
4. Rebuild from event logs at an explicit `sourceCut` and state/revision version.

In a single-threaded JVM you can capture snapshots **between logical events** when state is quiescent. Across multiple workers, grabbing maps at arbitrary moments **never** guarantees a globally consistent cut.

### 12.2. Bounded Queues and Immutable Handoff

If producers outrun consumers, copying batches into an unbounded queue just balloons heap. Enforce:

- Bounded queues and backpressure/rate limiting.
- Immutable batches once handed off.
- Offset commits aligned with state/sink durability.
- Dedup/revision guards for replays.
- Accurate retention, watermarks, and timer/window state.

**Immutable collections do not guarantee exactly-once.** They eliminate in-memory aliasing bugs; delivery semantics still rest on source, checkpoint, and sink protocols.

### 12.3. Window State and Live Map Views

`Map<WindowKey,List<Event>>` holds open windows. As watermarks advance, the operator deletes expired window state. A live `entrySet` traversed concurrently by another thread shifts unpredictably. To emit results when a window closes, emit a **finalized result value** or use the engine's checkpoint/snapshot mechanism.

When windows hold many events, copying raw events on every emission is expensive. Where supported, keep **incremental accumulators** like `(sum,count)` while preserving retraction/correction capability per contract.

## 13. Concurrency: Unmodifiable Does Not Mean Thread-Safe

### 13.1. Wrappers Do Not Lock the Backing Source

~~~java
List<Order> backing = new ArrayList<>();
List<Order> view =
        Collections.unmodifiableList(backing);
~~~

Even if readers call only `view.get()`, if a writer calls `backing.add()` without synchronization, `view` has **no consistent-snapshot or memory-visibility guarantee**. The wrapper blocks mutations only through the view interface.

### 13.2. Copying Under Synchronization Obeyed by All Writers

~~~java
List<Order> snapshot;
synchronized (guard) {
    snapshot = List.copyOf(sharedMutableOrders);
}
~~~

Every writer must mutate `sharedMutableOrders` under the **exact same `guard`** or equivalent protocol. If any writer bypasses the lock, copying still suffers data races. Even once the list snapshot is stable, mutable elements require their own policy.

`Collections.synchronizedList` guards individual methods through the wrapper, yet when **iterating the whole list via iterator/stream**, external synchronization on the wrapper is still required per its spec. Safe individual `get` calls do not make a multi-step loop transactional.

### 13.3. Atomic Publication of Immutable Lists

~~~java
AtomicReference<List<Order>> published =
        new AtomicReference<>(List.of());

// Writer finalized a candidate list it exclusively owns.
List<Order> next = List.copyOf(candidate);
published.set(next);

// Reader grabs a published reference.
List<Order> current = published.get();
long size = current.size();
~~~

When elements are immutable records and `candidate` is not mutated concurrently during copying, readers observe a stable batch within one JVM. `AtomicReference` provides atomic reference get/set and safe publication, yet **does not** commit other data or sink writes atomically alongside it.

### 13.4. `CopyOnWriteArrayList`

`CopyOnWriteArrayList` fits **read-heavy, write-rare** scenarios like small listener lists. Iterators traverse a snapshot of the backing array at iterator creation time; subsequent writes are invisible to that iterator. However, each mutation typically copies the whole backing array, making continuous updates on millions of rows prohibitively expensive at `O(n)` per write.

Nor does it deep-copy elements. If elements are mutable, snapshot iterators still observe internal element mutations.

### 13.5. `ConcurrentHashMap` Does Not Yield Global Snapshots Automatically

`ConcurrentHashMap.keySet()`, `values()`, and `entrySet()` support concurrent access per contract, yet iterators are **weakly consistent**: they may reflect partial updates and **do not represent an atomic cut across the entire map**.

~~~java
Map<Key, Value> copy =
        Map.copyOf(concurrentMap);
~~~

This call also **does not turn concurrent updates into a transactional snapshot**. For financial reporting or consistent checkpoints, use commit/epoch boundaries, MVCC, or versioned state. `ConcurrentHashMap` also rejects null keys/values, changing the data contract compared to `HashMap`.


## 14. Distributed Processing: Object Identity Does Not Cross the Network

Across multiple JVMs, each worker deserializes bytes into **separate Java objects**. A `List` in worker A is never the same object as a `List` in worker B, even if records share `orderId`. Still, **aliasing within each worker** causes bugs:

- A parser reuses a buffer while an accumulator keeps references to old payload objects.
- A partial map is handed to a network sender thread while the task keeps mutating it.
- A state view is handed to an auditor while the operator modifies state.
- Two asynchronous callbacks share `List<MutableEvent>` and both mutate it.

### 14.1. Serialization Does Not Guarantee a Clean Source Cut

Network serialization creates fresh objects on the receiver, yet if the sender serializes state **mid-update**, the fresh objects still represent an **inconsistent snapshot**. Verify:

1. Source snapshot/offset range or checkpoint alignment.
2. Partition ownership and zero duplicate entity counting.
3. Identical key serializers, schemas, rule versions, and currencies.
4. State checkpoints and sink commits aligned on the same logical boundary.
5. Retries/rebalances do not resend prior contributions as new ones.

**Copying objects is different from locking a distributed snapshot.**

### 14.2. Freezing Partial Maps Before Sending

~~~java
Map<GroupKey, Totals> partial =
        Map.copyOf(mutableAccumulator);

sender.submit(new PartialResult(
        sourceCutId, partitionId, ruleVersion, partial));
~~~

This **conceptual snippet** assumes the map is complete and not mutated concurrently. If `Totals` is a mutable accumulator, `Map.copyOf` still shares value references. Convert to `record Totals(long sumCents,long count)` or copy values per policy before sending.

So reducers do not double-count, partials also need `sourceCutId`, `partitionId`, `ruleVersion`, and commit/idempotency metadata. Two partials for the same partition caused by a retry **must never both be summed**. Structural snapshots alone do not prevent duplicate contributions.

### 14.3. Rebalances Need Owner Fencing

When a shard moves from worker A → B, local copies protect only in-worker object graphs. If A still emits side effects after B takes over, you need **owner epochs/fencing tokens and conditional commits**. You cannot fix a distributed state protocol by replacing `new HashMap<>(...)` with `Map.copyOf(...)`.

## 15. Costs: Balancing Copies, Views, and Lifetimes

| Choice | Approx. Creation Time | Extra Memory | Trade-offs |
| --- | --- | --- | --- |
| Alias assignment | `O(1)` | Negligible new reference | Shares mutations |
| `new ArrayList<>(n elements)` | `O(n)` copying references | Array of n refs + overhead | Shallow |
| `List.copyOf(mutable n elements)` | Typically `O(n)` | New unmodifiable container | Rejects null, shallow |
| `Collections.unmodifiableList(source)` | Typically `O(1)` | Small wrapper | Live backing |
| `source.subList(a,b)` | Typically `O(1)` | Small view | Backing retention/invalidation |
| Copy `k`-element slice | `O(k)` | Container for k refs | Mutable elements need separate copies |
| `Arrays.asList(array)` | Does not copy array | Small wrapper | Fixed-size backed array |
| Deep copy object graph | Graph/bytes dependent | Can be large | Requires explicit policy |
| `CopyOnWriteArrayList.add` | Typically `O(n)` per write | Copies backing array | Fits read-heavy/write-rare |
| `Map.copyOf(mutableMap)` | Typically `O(n)` entries | Mapping container | Shallow, no guaranteed iteration order |

These are **high-level complexities**, not benchmarks or implementation guarantees. `List.copyOf` can reuse an already-unmodifiable input; runtimes may optimize internal representations.

### 15.1. Illustrative Memory Budget

A list of one million references can take **several MiB** just for its backing array, depending on compressed references, object alignment, and JVM. Copying that list five times adds five extra arrays, yet **does not automatically clone every `Order` object five times**.

Conversely, holding a 20-element `subList` can retain the backing array of a one-million-element list. Copying 20 elements costs far less than pinning the huge backing array over a long lifetime.

### 15.2. What to Measure Before Deciding

- Allocation rate and bytes allocated per batch.
- Peak heap, GC pauses, and object lifetimes.
- Retained heap of `subList`/views.
- Copy, serialization, and deserialization time.
- p95/p99 latency, throughput, backpressure, and queue depth.
- Batch/shard sizes and nested mutable element counts.
- Whether sum/count/keys reproduce across retries and repartitioning.

Optimization must preserve **correctness and end-to-end pipeline cost**, not just trim allocations inside one method. A few extra MiB of copying can be well worth eliminating mutable-state sharing bugs; copying a huge list just to check `size()` is unnecessary.

## 16. Situational Selection Table

| Context | Preferred Option | Why |
| --- | --- | --- |
| Method only reads a stable source | Alias/reference | Zero copy needed |
| Consumer exclusively owns mutable working list | Ownership transfer or `new ArrayList<>(...)` | Permits sorting/removal |
| Reader will reuse its buffer | `List.copyOf` of immutable DTOs | Handoff detached from backing |
| Read-only API intentionally reflecting live state | `Collections.unmodifiableList` | Intentional live view |
| Need point-in-time snapshot | Copy under consistent cut + immutable elements | Stable as inputs evolve |
| Immediately process a list slice under same owner | `subList` | Avoids allocations |
| Keep a small slice long-term from huge source | Copy the small slice | Avoids retained memory |
| Need fixed-size list backed by an array | `Arrays.asList` | Backed array, bidirectional `set` |
| Need independent map edits | `new HashMap<>(source)` | Detached mappings |
| Return key set without exposing map mutations | `Set.copyOf(map.keySet())` | Prevents live view leakage |
| Need deterministic output order | `TreeMap`/sort comparator | HashMap/Map.copyOf promise no order |
| Read-heavy/write-rare listener list | `CopyOnWriteArrayList` | Snapshot iterator structure |
| Concurrent mutable keyed state | `ConcurrentHashMap`/state backend | Concurrent access, not global snapshots |
| Nested mutable values | Immutable DTOs/per-level deep copy | Shallow copy insufficient |
| Distributed source-cut report | Checkpoints/versioned manifests | Java copying insufficient for consistency |

### 16.1. A Decision Workflow

1. **Who can mutate source during result's lifetime?** If nobody, a reference or view may suffice.
2. **Must the consumer sort/add/remove?** If yes, transfer ownership or make a mutable copy.
3. **Must the consumer read point-in-time values?** If yes, snapshot at a consistent boundary.
4. **Do elements hold mutable state?** If yes, structural copying alone is insufficient.
5. **Is the result held long-term or sent across threads/nodes?** Account for backing retention, safe publication, and serialization.
6. **Is a cluster-wide source cut/checkpoint needed?** Enforce state/commit protocols.
7. **Is copy cost high?** Measure allocations, GC, retained heap, and latency to pick the right boundaries.


## 17. Collection Ownership Test Matrix

| Scenario | Pass Criteria |
| --- | --- |
| `b=a` on `ArrayList` | `a==b` and mutations through b reflect in a |
| `new ArrayList<>(a)` | Post-copy structural changes to a do not alter b's structure |
| Mutable elements | Internal element mutations show through shallow copies |
| `List.copyOf` from mutable list | Post-copy source structural edits do not alter result list |
| `List.copyOf` with null element | Throws `NullPointerException` |
| `List.copyOf` with immutable DTOs | Stable snapshot across immutable fields |
| `Collections.unmodifiableList(a)` | Blocks writes via wrapper, reflects writes via a |
| `subList.set` | Modifies backing parent |
| External structural edit to backing while holding `subList` | Never rely on view after invalidation |
| Long-lived `subList` on large list | Check retained heap and prefer copying the small slice |
| `List.copyOf(source.subList(...))` | Result independent of post-copy backing structural changes |
| `Arrays.asList(array).set` | Mutates backing array |
| `Arrays.asList(...).add` | Throws `UnsupportedOperationException` |
| `Map.keySet().remove(k)` | Deletes mapping from backing map |
| `Map.copyOf(map)` | Detached mappings; never assume iteration order |
| `Map.copyOf` with null key/value | Throws `NullPointerException` |
| Map value is mutable list | `Map.copyOf` still shares value object |
| `stream().toList()` | Materialized unmodifiable result list |
| `Collectors.toList()` | Code makes no concrete list type/mutability assumptions |
| Concurrent writer during `List.copyOf` | Must synchronize; no automatic consistent snapshot |
| `AtomicReference` publishing immutable batch | Readers safely observe published reference |
| `CopyOnWriteArrayList` iterator | Traverses snapshot of backing array at iterator creation |
| `ConcurrentHashMap` iterator | Never assume whole map reflects a single cut |
| Reader calls `clear` after handoff | Batch snapshot retains all rows |
| Source manifest missing partition | List copy cannot prove completeness |
| Window state mutated during checkpoint | Requires consistent cut/epoch, not mere view |
| Retry sends second partial | Never merges both attempts |
| Sort order varies after parallelism | Explicit comparator and tie-breaker |
| `long` sum overflow | Caught via `Math.addExact`/appropriate numeric type |
| Zero-amount order | Count still increments if order is valid |

### 17.1. Property-Based Tests

Randomly generate input lists and mutation sequences, then verify:

1. **Container separation:** after `copy = new ArrayList<>(source)`, `source.add/remove/set` does not change `copy`'s structure.
2. **View reflection:** valid edits on a backing list reflect in its view; do not assert this for `subList` after external structural modification.
3. **Shallow sharing:** when elements are mutable, element mutations can show through shallow copies.
4. **Snapshot with immutable values:** after handoff, producer structural edits do not alter the published batch.
5. **Map views:** removing a key via `keySet` updates the backing map without affecting copied maps.
6. **Null policy:** switching from `new ArrayList` to `List.copyOf` does not silently alter null handling.
7. **Ordering:** output uses comparators/tie-breakers where determinism is required.
8. **No state exposure:** APIs never accidentally leak internal mutable collections to unauthorized callers.
9. **Retry equivalence:** two runs over the same source cut on valid snapshots produce identical sum/count/groups.
10. **Safe handoff:** readers never observe partial data prior to snapshot publication.
11. **No double contribution:** distributed partition retries are never summed twice.
12. **Memory lifetime:** keeping a small slice never unexpectedly pins a giant backing array.

Property-based tests still need **integration tests** covering queues, checkpoints, sink transactions, and coordinators in the real engine.

## 18. Practice Exercises with Answers

### 18.1. Is a New Variable a Copy?

~~~java
List<String> a = new ArrayList<>(List.of("A"));
List<String> b = a;
b.add("B");
~~~

**Question:** What does `a` contain? **Answer:** `[A, B]`. Both variables point to the same ArrayList.

### 18.2. Shallow Copy with Mutable Element

~~~java
StringBuilder item = new StringBuilder("HCM");
List<StringBuilder> a = new ArrayList<>(List.of(item));
List<StringBuilder> b = new ArrayList<>(a);
item.append("-UPDATED");
~~~

**Question:** What does `b.get(0)` contain? **Answer:** `HCM-UPDATED` because the `StringBuilder` element reference is shared.

### 18.3. Is a View a Snapshot?

~~~java
List<String> a = new ArrayList<>(List.of("A", "B"));
List<String> b = Collections.unmodifiableList(a);
a.set(0, "X");
~~~

**Answer:** `b.get(0)` is `X`. The wrapper blocks mutation via b while reflecting mutation via a.

### 18.4. Should a Small `subList` Be Kept Long-Term?

A reader holds a one-million-element list; an audit stage needs 20 elements for one hour.

**Answer:** Prefer `List.copyOf(source.subList(from,to))` or `new ArrayList<>(...)` after ensuring a consistent source cut. Keeping `subList` can pin the entire large backing array for an hour.

### 18.5. What Can `Arrays.asList` Modify?

~~~java
String[] array = {"A", "B"};
List<String> fixed = Arrays.asList(array);
fixed.set(0, "X");
fixed.add("C");
~~~

**Answer:** `set` changes `array[0]` to X, whereas `add` throws `UnsupportedOperationException` because it is a fixed-size list.

### 18.6. Why Not Return `Map.keySet` Directly?

~~~java
Set<String> keys = internalMap.keySet();
keys.remove("HN");
~~~

**Answer:** If the map supports it, this removes the HN mapping from `internalMap`. An API promising a read-only key snapshot should return `Set.copyOf(internalMap.keySet())` at a consistent boundary; if a live view is intended, document it clearly and block callers from mutating backing state.

### 18.7. Does `List.copyOf` Make Every Order Immutable?

A `List<MutableOrder>` is copied via `List.copyOf`, then a worker mutates `order.amountCents`.

**Answer:** No. The snapshot detaches container structure while keeping element references. Use immutable Order DTOs or field-level deep copies.

### 18.8. Is `Collections.unmodifiableMap` Enough for Checkpointing?

A window state map updates HCM and DN in two consecutive steps.

**Answer:** No. The wrapper is a live view. Even `Map.copyOf` between the two steps does not guarantee a transactional snapshot. You need a checkpoint/epoch consistent cut.

### 18.9. `CopyOnWriteArrayList` at Millions of Writes/Sec?

**Answer:** Usually unreasonable: every mutation copies the backing array. It favors read-heavy, write-rare workloads.

### 18.10. When Is a Shared Reference a Good Choice?

A method only reads an immutable `List<Order>` during the call, keeps no reference afterward, and no thread mutates it.

**Answer:** You can pass it directly without copying defensively against an impossible mutation under the ownership contract.

### 18.11. Does a Local Copy Prove Completeness in Distributed Processing?

A worker holds a clean snapshot of P0 while the source manifest still has P1 unfinished.

**Answer:** No. Copying protects local data, while completeness requires source cuts, manifests, partition coverage, and a commit registry.

### 18.12. Does `stream().toList()` Track Subsequent Source Changes?

A reader ran terminal `stream().filter(...).toList()` and then added a matching record to the source.

**Answer:** The result is materialized and does not automatically add new records. However, mutable elements already inside the result can still change internally.

## 19. Handoff Design Checklist

- **Identity:** New alias or separate container? How does `==` differ from `equals`?
- **Owner:** Who may mutate source/result, and when does ownership transfer?
- **Lifetime:** Will the reader reuse or clear its buffer after handoff?
- **Structure:** Must `add/remove/set/sort` be isolated from source?
- **Elements:** Do elements or nested values hold mutable state?
- **Null:** Does `List.copyOf/Map.copyOf` rejecting nulls match the contract?
- **Order:** Must source order be preserved or a deterministic tie-breaker enforced?
- **Views:** Are `subList`, `Arrays.asList`, and `Map.keySet` backing semantics documented?
- **Retention:** Could a small view pin a large backing collection longer than necessary?
- **Concurrency:** Are concurrent writers active; is copying guarded by lock/epoch?
- **Publication:** Is the immutable snapshot safely published to readers?
- **Streaming:** Do windows, timers, and keyed state have source cuts, checkpoints, and lateness policies?
- **Distributed:** Are all partitions covered, retry double-counts prevented, and writers fenced?
- **Performance:** Are copy allocations, GC, and retained heap measured?
- **Testing:** Tested post-handoff mutation, nested elements, subLists, nulls, Map views, and retries?
- **Documentation:** Does the API state whether it returns a live view, mutable copy, or immutable snapshot?

## 20. Summary: Choose by Data Contract

**Shared references** are lightest when stages respect an ownership contract with no unintended mutations. **Copying** builds an independent container at handoff boundaries, yet remains a **shallow copy** unless you explicitly clone elements/nested state. **Views** like `subList`, `Arrays.asList`, and `Map.keySet` are cheap yet coupled to backing data; `Collections.unmodifiableList` blocks writes through the wrapper without preventing the backing owner from changing data.

In **DATA_PROCESSING**, copy/view/reference choices directly impact **filtering, sorting, grouping, joining, aggregation, and publication**. For batch jobs, lock source cuts and copy at handoffs; for streaming, pair consistent snapshots with keyed state, timers, and checkpoints; for distributed jobs, add partition ownership, retry idempotency, and sink commits. The goal is neither copying the most nor the least, but **keeping data faithful to the intended point in time and grain at sensible RAM/GC cost with reproducible results**.

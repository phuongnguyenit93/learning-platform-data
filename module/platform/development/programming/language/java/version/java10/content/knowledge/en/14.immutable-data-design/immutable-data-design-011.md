# Evaluating Copy, Allocation, and Reuse Costs in Read-Only Data Design in Java

## Lesson Objectives

Designing **read-only** data is not simply replacing an `ArrayList` with `List.copyOf`. Every protection approach trades off **safety against source changes**, **traversal and copy passes**, **memory allocation**, **object lifetimes**, and **reusability**.

Since Java 10, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` support creating unmodifiable collections from existing sources. These methods, alongside `List.of`/`Set.of`/`Map.of`, `Collections.unmodifiableXxx`, and unmodifiable collectors, all remain relevant in modern Java. No single option is optimal for every scenario; understand **semantic contracts first**, then evaluate performance.

After this lesson, you will:

- Distinguish *snapshot*, *unmodifiable view*, mutable collections, and immutable objects.
- Identify the work involved when copying `List`, `Set`, or `Map`: reading the source, validating data, building storage, keeping references, and allocating.
- Explain why `copyOf` **can** reuse an unmodifiable collection, yet you must not rely on object identity or a fixed allocation count.
- Avoid repeated copying on hot paths without sacrificing defensive copies at data ownership boundaries.
- Evaluate costs measurably with benchmarks and profilers instead of guessing from API names.
- Write a Java 17+ example for a value object publishing an unmodifiable list.

## 1. First Define What “Read-Only” Means

At least four requirements are commonly lumped together:

| Requirement | Example | What Is Actually Guaranteed |
| --- | --- | --- |
| Cannot modify via the received reference | `Collections.unmodifiableList(source)` | Edits through the wrapper are rejected; **the source can still change** |
| Point-in-time structural snapshot | `List.copyOf(source)` | Result does not reflect subsequent structural changes to the source |
| Pre-built fixed set of values, unmodifiable | `List.of("A", "B")` | No mutable source collection needed |
| Deeply immutable data state | List containing immutable value objects | Must ensure **inner elements** cannot change either, not just List structure |

This is a distinction in **business correctness**, not a micro-optimization. Do not choose a cheaper view if the contract genuinely requires a snapshot. Conversely, do not repeatedly create snapshots if consumers intentionally want to observe live updates from a managed source.

### Snapshot and View Example

~~~java
var source = new ArrayList<>(List.of("An", "Binh"));

var snapshot = List.copyOf(source);
var view = Collections.unmodifiableList(source);

source.add("Chi");

System.out.println(snapshot); // [An, Binh]
System.out.println(view);     // [An, Binh, Chi]
~~~

Neither permits modification through the returned reference. Yet `view` stays backed by `source`, whereas `snapshot` kept the data structure as of the `copyOf` call. Application correctness dictates whether seeing `"Chi"` is desired.

## 2. Comparing Options and Sources of Cost

| Creation Approach | Copies Source Structure? | Can See Later Source Changes? | Characteristics to Evaluate |
| --- | --- | --- | --- |
| `List.of(a, b)` | Does not copy from a source collection | No source collection passed in | Creates an unmodifiable collection from elements; implementations may optimize for small counts |
| `List.copyOf(source)` | Snapshot semantics; may reuse suitable source | Does not reflect source structural changes | Traversal/validation/allocation may be needed; depends on source |
| `Set.copyOf(source)` | Snapshot semantics and deduplication | Does not reflect source structural changes | Adds uniqueness, `equals`/`hashCode` work, no guaranteed order |
| `Map.copyOf(source)` | Mapping snapshot semantics; may reuse | Does not reflect source mapping changes | Reads entries, checks non-null keys/values, organizes mappings |
| `Collections.unmodifiableList(source)` | Does not snapshot contents | **Yes** | Usually a lightweight wrapper/view, yet does not isolate source |
| `Collections.unmodifiableMap(source)` | Does not snapshot mappings | **Yes** | Unmodifiable view, still sees operations on original Map |
| `new ArrayList<>(source)` | Creates a new structural List copy | Does not reflect source structural changes | Result is **mutable**, suitable when further edits are needed |
| `new ArrayList<>(source)` then `unmodifiableList(...)` | Copies then wraps with view | No, if no other reference can mutate the copy | Useful if `null` must be preserved where `List.copyOf` rejects it |

**Important:** do not equate “copies” with a fixed object count or byte count. That is a *data-contract* property; object counts, backing storage structures, validation strategies, and optimization opportunities are implementation details varying across JDKs and source types.

## 3. Cost of `copyOf` Depends on the Source

Common factories:

~~~java
List<String> names = List.copyOf(sourceNames);
Set<String> roles = Set.copyOf(sourceRoles);
Map<String, Integer> scores = Map.copyOf(sourceScores);
~~~

### 3.1. Mutable Source: Usually Needs Reading and Packaging Data

If the source is a mutable `ArrayList`, the `List.copyOf(source)` result must retain stable structural contents after the call completes. Thus an implementation cannot simply wrap `source` directly and still guarantee snapshot behavior as `source` continues to `add`/`remove`.

Normally, to form the snapshot, the runtime needs to **read elements and store references into the resulting structure**. For `n` elements, the work and storage space relate to the element count, not just the variable name. However:

- No standard **timing or byte/allocation number** is promised by the Java API.
- Actual cost depends on source type, element count, implementation, memory layout, JIT, and GC.
- `List.copyOf` forbids `null` elements; checking and constructing the result is an essential part of the contract.
- Element objects **are not deep-copied**. Copying a 10,000-element list does not mean cloning 10,000 inner domain objects; typically **references** are stored.

With `Set.copyOf`, element uniqueness must be handled; `Set.copyOf(List.of("A","A"))` keeps a single `"A"`. With `Map.copyOf`, mapping pairs must be preserved and `null` keys or values rejected. These cases differ in cost from List and also depend on element/key `equals`/`hashCode` quality.

### 3.2. Already-Unmodifiable Source: May Be Reused

~~~java
var original = List.of("A", "B");
var again = List.copyOf(original);
~~~

When the source is already a suitable unmodifiable List, `List.copyOf` **may** reuse the same instance instead of copying contents. `Set.copyOf` and `Map.copyOf` can similarly reuse suitable unmodifiable sources per their contracts.

**Do not treat this as a guarantee that `original == again`** and do not rely on “zero allocation.” Collections created by these factories are **value-based**: code should not depend on reference equality, `System.identityHashCode`, or use them as synchronization monitors. To compare contents, use `equals`.

`Collections.unmodifiableList(mutableSource)`, even though it prevents edits via the wrapper, remains a **view whose observable contents can change** when `mutableSource` is modified. Therefore, do not assume `List.copyOf(view)` merely returns `view` while still preserving snapshot guarantees. Unmodifiability through one reference **differs** from contents being unchangeable from another reference.

### 3.3. With Multiple Data Layers, Which Layer Is “Copied”?

~~~java
var source = new ArrayList<ArrayList<String>>();
var inner = new ArrayList<>(List.of("A"));
source.add(inner);

var outer = List.copyOf(source);
inner.add("B");

System.out.println(outer.get(0)); // [A, B]
~~~

`outer` disallows adding/removing elements, yet it still references `inner`, a mutable `ArrayList`. This is a **shallow snapshot** of the outer list. If end-to-end immutability is required, each element must be deliberately copied or converted using appropriate value objects.

For example, each inner List can be processed with `List.copyOf` and then the outer List created with `List.copyOf` after checking `null` policy; however, that adds copying cost. Evaluate protection needs at **every layer**, not just the outer layer.

## 4. Trade-Offs Between Allocation and Object Lifetimes

### 4.1. Allocation Does Not Immediately Mean Poor Performance

A new snapshot may allocate extra objects or backing arrays; many short-lived snapshots can add pressure to the allocator and GC. Yet from that alone you **cannot** conclude one API is always slower than another:

- The JIT can optimize specific paths depending on actual conditions.
- Collection size and element/mapper work can dominate wrapper cost.
- Modern GCs heavily optimize many short-lived object patterns; results must be measured on matching application loads.
- Dropping a defensive copy to save an allocation can introduce data bugs far outweighing any measured gain.

When comparing, clarify whether **throughput**, **latency**, **allocation rate**, or **heap footprint** is the target. Different goals can favor different results.

### 4.2. Repeated Copying Can Be Unnecessary Cost

~~~java
List<String> source = getNames();

// Design that may allocate many unnecessary snapshots:
for (int i = 0; i < 100; i++) {
    useNames(List.copyOf(source));
}
~~~

If `source` is mutable yet unchanged throughout processing, each call can trigger repeated copying or checking work. A clearer pattern is usually:

~~~java
List<String> namesSnapshot = List.copyOf(source);

for (int i = 0; i < 100; i++) {
    useNames(namesSnapshot);
}
~~~

These snippets are **illustrative**: `getNames()` and `useNames(...)` must be defined in a real program. Hoisting the snapshot outside the loop is valid only when intentionally keeping **the same content version** across all 100 uses. If the requirement is to read the latest source updates on every iteration, the two snippets are not semantically equivalent.

### 4.3. Create Snapshots at the Right Ownership Boundary

A solid design typically:

1. Receives mutable data from the caller.
2. Validates data against the API contract.
3. Creates **one defensive snapshot** at the constructor/factory or object-ingestion boundary.
4. Stores that snapshot in a `final` field when appropriate.
5. Returns that same unmodifiable snapshot reference through getters, **without recreating a snapshot on every read**.

This avoids external modifications to the input collection after object initialization, while also avoiding repeated copying on every getter call.

That does not mean every getter needs `copyOf`: if an object already owns an unmodifiable snapshot and guarantees no other mutation path is exposed, the getter can return that reference directly.

## 5. Runnable Java 17+ Demonstration Program

The example illustrates snapshots, views, pre-built collections, constructor copying, Set deduplication, Map snapshots, and shallow-copy limits. It avoids timing via a single measurement because single-run timing output is unstable and easily misleads.

Save the entire code into **ReadOnlyCostDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class ReadOnlyCostDemo {
    record Catalog(List<String> tags) {
        Catalog {
            tags = List.copyOf(tags); // Defensive snapshot at object-creation boundary
        }
    }

    private static void checkUpdate(List<String> list) {
        try {
            list.add("Moi");
            System.out.println("snapshot update: allowed");
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                    "snapshot update: UnsupportedOperationException"
            );
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("An", "Binh"));
        var snapshot = List.copyOf(source);
        var liveView = Collections.unmodifiableList(source);

        source.add("Chi");

        System.out.println("source: " + source);
        System.out.println("snapshot: " + snapshot);
        System.out.println("view: " + liveView);
        checkUpdate(snapshot);

        var fixed = List.of("Java", "SQL");
        var copied = List.copyOf(fixed);
        // Compare by content, not object identity.
        System.out.println("logical content same: " + fixed.equals(copied));

        var catalogSource = new ArrayList<>(List.of("Backend", "Core"));
        var catalog = new Catalog(catalogSource);
        catalogSource.add("Extra");
        System.out.println("catalog tags: " + catalog.tags());
        System.out.println("catalog read size: " + catalog.tags().size());

        var unique = Set.copyOf(List.of("A", "A", "B"));
        System.out.println("unique size: " + unique.size());

        var sourceMap = new HashMap<String, Integer>();
        sourceMap.put("an", 9);
        var mapCopy = Map.copyOf(sourceMap);
        sourceMap.put("binh", 8);

        System.out.println("map snapshot size: " + mapCopy.size());
        System.out.println("map source size: " + sourceMap.size());

        var mutableElement = new StringBuilder("old");
        var shallow = List.copyOf(List.of(mutableElement));
        mutableElement.append("-new");
        System.out.println("shallow element: " + shallow.get(0));
    }
}
~~~

Compile and run from the file's directory using JDK 17 or later:

~~~bash
javac ReadOnlyCostDemo.java
java ReadOnlyCostDemo
~~~

Exact output:

~~~text
source: [An, Binh, Chi]
snapshot: [An, Binh]
view: [An, Binh, Chi]
snapshot update: UnsupportedOperationException
logical content same: true
catalog tags: [Backend, Core]
catalog read size: 2
unique size: 2
map snapshot size: 1
map source size: 2
shallow element: old-new
~~~

Explanation:

- `snapshot` retains the two original elements, whereas `liveView` tracks `source`; that is a **semantic** difference, not interchangeable just because one looks lighter.
- `checkUpdate(snapshot)` proves the resulting collection disallows modification.
- `fixed.equals(copied)` verifies equal contents, **without** assuming whether `List.copyOf` allocates a new object or reuses one.
- `Catalog` uses a record compact constructor to create the snapshot **once at initialization**; modifying `catalogSource` afterward does not alter `catalog.tags()`. Reads of `catalog.tags()` simply use the stored value in the record without re-calling `copyOf`.
- `Set.copyOf` removes duplicate values. Output prints only `size()`, avoiding dependence on Set iteration order.
- `Map.copyOf` captures a snapshot of mappings at the call site. Output prints only `size()`, avoiding dependence on Map iteration order.
- `shallow` is an unmodifiable List, yet the `StringBuilder` inside remains mutable; external changes to the object remain observable.

In this program, `Catalog`'s elements are all immutable `String`s. If a record contains mutable objects, calling `List.copyOf` in the constructor **is not enough** to guarantee deep immutability.

## 6. When Is `List.of` More Efficient Than Building a List and Copying?

When values are already known upfront:

~~~java
var tags = List.of("java", "api", "core");
~~~

is usually clearer than:

~~~java
var temp = new ArrayList<String>();
temp.add("java");
temp.add("api");
temp.add("core");
var tags = List.copyOf(temp);
~~~

The first form avoids **manually creating an intermediate mutable collection** only to convert it into an unmodifiable collection, while clearly expressing fixed inline data. Even so, do not infer from this that every `List.of` expression always allocates less or runs faster in every situation; bytecode, runtime, and JIT optimizations all play a role.

Similarly, for fixed key/value pairs, `Map.of` or `Map.ofEntries` can replace building a `HashMap` followed by `Map.copyOf`. If the source is already a `Collection` or `Map` provided by another module, `copyOf` expresses intent more clearly and usually takes less code than manual conversion.

## 7. `copyOf` and Unmodifiable Views: You Cannot Optimize by Changing to the Wrong Contract

Example of a service publishing an updatable user list:

~~~java
var source = new ArrayList<>(List.of("An"));
var view = Collections.unmodifiableList(source);

source.add("Binh");

System.out.println(view); // [An, Binh]
~~~

Here `view` reflects the source and rejects edits through the view reference. If the consumer's requirement is “read the latest state,” taking a single snapshot would return **stale data**. Thus a snapshot **cannot always replace a view**.

Conversely, if the requirement is “the result must not change after being returned,” then:

~~~java
var source = new ArrayList<>(List.of("An"));
var snapshot = List.copyOf(source);

source.add("Binh");
System.out.println(snapshot); // [An]
~~~

A view of the source fails that contract. Picking a view solely to avoid copying can introduce hard-to-control bugs, especially when consumers use the list at a different time than producers.

A reasonable option in some designs is to **privately own a mutable collection** that never escapes the module, update it in a controlled manner, and return only an unmodifiable view. However, other code observing through the view will see subsequent changes; that behavior must be documented clearly in the API.

## 8. Reusing Snapshots Instead of Repeated Copying

### 8.1. A Snapshot Can Be Shared Across Many Consumers

When data changes infrequently, a module can build **one unmodifiable snapshot version** and distribute that reference to many consumers. This avoids having every consumer copy the entire dataset.

Idea:

~~~java
final class CatalogService {
    private List<String> current = List.of();

    public synchronized void replaceAll(List<String> names) {
        current = List.copyOf(names);
    }

    public synchronized List<String> currentSnapshot() {
        return current; // Already unmodifiable, no need to copy on every read
    }
}
~~~

This is an **illustrative snippet to place in an appropriate Java file**, not a standalone program. The synchronized methods illustrate coordinated access so the `current` field is published consistently. The API contract is that each call to `currentSnapshot()` receives **a version**: after `replaceAll`, subsequent calls may get the new version while consumers already holding an old snapshot continue reading the old version.

If the requirement is simply swapping snapshot references with non-blocking reads, another design can use `volatile List<String>` (or `AtomicReference<List<String>>`) combined with building the snapshot before publishing. **Safe publication**, update rules, and data lifetimes must be ensured; unmodifiable collections **do not automatically solve all concurrency problems**.

### 8.2. Pre-Computed Snapshots Help When Reads Outnumber Writes

If a configuration experiences thousands of reads between two updates, creating the snapshot **once per update** can reduce work compared to copying on every read. Conversely, if the dataset is huge and mutates continuously, rebuilding the entire snapshot on every update can be substantial.

That is a trade-off among:

- **Read path:** quickly obtaining published content, usually benefiting from reusing one snapshot.
- **Write/update path:** work to build a new version, potentially including copying and validation.
- **Consistency:** whether consumers see a fixed version or must observe updates immediately.
- **Memory retention:** how many old snapshot versions remain referenced by consumers.

Do not calculate only the cost of a single `copyOf` call while ignoring call frequency and snapshot lifetimes.

## 9. Additional Notes on Set, Map, `null`, and Duplicates

### 9.1. `Set.copyOf` Must Preserve Uniqueness

~~~java
var source = List.of("A", "A", "B");
var unique = Set.copyOf(source);

System.out.println(unique.size()); // 2
~~~

`Set.copyOf` eliminates duplicate elements per `equals` and may retain an arbitrary representative among equal objects. Do not rely on iteration order or assume the first/last element is always kept.

Organizing a Set typically involves extra element comparisons and hashing. Cost is affected by element type, `hashCode` quality, duplicate ratio, and implementation. Do not assume `Set.copyOf` has the same cost as `List.copyOf` merely from the similar name.

### 9.2. `Map.copyOf` Does Not Preserve `LinkedHashMap` Order

~~~java
var source = new LinkedHashMap<String, Integer>();
source.put("A", 1);
source.put("B", 2);

var snapshot = Map.copyOf(source);
~~~

The result does not guarantee iteration order `A` before `B`. If display order matters, model that requirement separately; do not rely on the order of `entrySet()` on a Map snapshot.

These factories also forbid `null`:

- `List.copyOf` and `Set.copyOf` reject `null` elements.
- `Map.copyOf` rejects a `null` source, any `null` key, or any `null` value.
- `List.of`, `Set.of`, and `Map.of` also disallow `null` data.

Do not “optimize” by replacing `List.copyOf(source)` with `Collections.unmodifiableList(source)` if `null` handling and content freezing are part of the contract. The two APIs are not semantically interchangeable.

### 9.3. Sources Containing `null` When Snapshots Must Retain `null`

If business rules truly allow a `List` to contain `null`, `List.copyOf` is unsuitable. You can choose:

~~~java
var source = new ArrayList<String>();
source.add("A");
source.add(null);

// Structural snapshot then wrap, allowing null to be kept:
List<String> snapshotWithNull =
        Collections.unmodifiableList(new ArrayList<>(source));
~~~

This approach keeps the intermediate mutable copy privately inside the wrapper without leaking a reference to mutate; thus later changes to `source` do not propagate to `snapshotWithNull`. This option carries **copy and wrapper allocation cost**, yet honors the required data policy.

`Stream.toList()` from Java 16 also returns an unmodifiable List and can contain `null`, yet do not overuse converting a Collection into a Stream just to replace `List.copyOf` when a pipeline is not genuinely needed. Choose the approach that expresses the contract most clearly.

## 10. Immutability and Thread Safety Are Two Different Concerns

If one thread is mutating an `ArrayList` or `HashMap` while another calls `copyOf` without coordination, do not assume the copy captures an **atomic and consistent** snapshot of all data. Depending on the collection and timing, the operation can fail or observe unexpected state.

When data crosses threads:

1. Define explicitly which thread/lock may update the source.
2. Capture the snapshot from a **consistent source state** using an appropriate synchronization mechanism.
3. Safely publish the snapshot to consumers (such as via `final` fields, `volatile`, locks, or suitable concurrent constructs).
4. Prevent consumers from mutating snapshot structure; additionally control mutable keys/values inside.

Unmodifiable only guarantees no modification **through the returned collection**; it does not automatically make every referenced object thread-safe. And `Collections.unmodifiableList` creates a view that does not stop other threads from updating the source.

## 11. Evaluating Performance by Measuring Rather Than Guessing

To decide whether a snapshot approach is worth its cost, measure in a **real application context** and state assumptions explicitly.

### 11.1. Variables to Hold Constant When Comparing

- **Source size:** `n` elements/entries and realistic size distribution.
- **Source type:** `ArrayList`, `LinkedHashSet`, `HashMap`, unmodifiable factory result, or view wrapping a mutable source.
- **Element type:** simple objects, elements with expensive `equals`/`hashCode`, duplicate ratio in a Set.
- **`null` policy:** if two approaches differ in accepting `null`, align semantics first; do not compare two different problems.
- **Read/update frequency:** snapshot per read differs from snapshot per update.
- **Live versions retained:** do consumers hold old snapshots for long periods?
- **Environment:** JDK version, hardware, warmup, GC, heap settings.

### 11.2. Useful Metrics

| Metric | Question |
| --- | --- |
| Latency or throughput | How long does one snapshot-creation/config-read cycle take under a realistic workload? |
| Allocated bytes/op | How much new memory does each call allocate according to measurement tools? |
| Allocation rate | At the current call frequency, how many bytes/second does the system allocate? |
| GC frequency/pause | Does this change noticeably increase GC pressure or pauses? |
| Retained heap | Do old snapshots remain referenced and increase long-lived memory usage? |
| Correctness | Do consumers observe unintended data changes or not? |

### 11.3. Benchmarking in the Right Direction

For Java, OpenJDK's **JMH (Java Microbenchmark Harness)** is suitable for microbenchmarking; use warmup, multiple iterations/forks, and proper result consumption (blackholes/returns) to prevent the compiler from eliminating unused work. To analyze allocation/GC in a real application, Java Flight Recorder (JFR) or a suitable profiler can be used.

Do not measure a single call using:

~~~java
long start = System.nanoTime();
List<String> result = List.copyOf(source);
long nanos = System.nanoTime() - start;
~~~

and conclude `copyOf` is always fast or slow. A single-call timing like that can be skewed by JIT, clock resolution, system activity, GC, and data traits. The snippet above only illustrates reading elapsed time, **not a reliable benchmark**.

A good benchmark must also compare equivalent goals. Comparing `List.copyOf(source)` against `Collections.unmodifiableList(source)` may show the wrapper is lighter in an experiment, yet the wrapper **does not create a snapshot** — so the two do not share the same data contract.

## 12. Common Mistakes When Trying to Optimize Read-Only Data

| Misconception | Problem | How to Handle |
| --- | --- | --- |
| “`copyOf` always allocates a new object” | May reuse a suitable unmodifiable source | Do not rely on `==`; measure the actual case |
| “`copyOf` always costs only O(1)” | With a mutable source, snapshot stability must be kept; wrapping directly cannot guarantee a snapshot | Check data volume and measure workload |
| “`Collections.unmodifiableList` is also a snapshot” | View reflects source changes | Use `List.copyOf` when contents must stay fixed |
| “Only copying in every getter is safe” | If the field already holds a private snapshot with no other mutation paths, repeated copying is usually unnecessary | Snapshot at the ownership boundary |
| “Unmodifiable equals deep immutability” | Mutable element objects can still change state | Control the element layer; avoid mutable keys |
| “Optimizing `List.copyOf` into a view is always beneficial” | Can change semantics, causing unexpected data mutations | Put correctness ahead of benchmarks |
| “`Set.copyOf` has the same cost as `List.copyOf`” | Set must handle duplicates and equality | Measure by data type and distribution |
| “`Map.copyOf` preserves `LinkedHashMap` order” | Iteration order of the resulting Map is not guaranteed | Sort separately if order is needed |
| “Unmodifiable collections are automatically thread-safe” | Source may be mutated concurrently; elements may be mutable | Synchronize source and safely publish snapshots |
| “One `nanoTime` measurement is enough” | High noise, JIT/GC, and compiler optimizations | Use JMH/profilers and representative workloads |
| “Reducing allocations is the ultimate optimization” | Latency, throughput, retention, and correctness all matter | Set clear goals and measure multiple metrics |

## 13. Self-Check Exercises

Given a standalone snippet inside a method:

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var copied = List.copyOf(source);
var view = Collections.unmodifiableList(source);

source.add("C");

// 1. What is copied.size()?
// 2. What is view.size()?
// 3. Should you rely on copied == List.copyOf(copied)?
// 4. If copied is created once when constructing an object, must you copy again
//    on every getter call?
// 5. If elements in copied are StringBuilder, can external references still
//    mutate them?
~~~

**Answers:**

1. `copied.size() == 2`, because it is a structural snapshot at call time.
2. `view.size() == 3`, because the wrapper reflects the source adding `"C"`.
3. **No**. `List.copyOf` may reuse an unmodifiable source, yet promises no reference identity; these factories should be used by value.
4. **Not necessarily**. If the object already owns an isolated snapshot, cannot be mutated by any other path, and the return contract permits sharing it, the getter can return the same unmodifiable reference.
5. **Yes**. `List.copyOf` does not deep-copy elements; if a mutable object is modified via another reference, observed contents in the List can change too.

**Advanced scenario:** an application has 100,000 config reads and 1 update per minute. Should you copy on every read or create a snapshot on update and publish it to readers? Consider **creating the snapshot on update**, reusing it on the read path, and ensuring safe publication. Still, do not draw final performance conclusions before verifying usage patterns and measuring real data.

## 14. Takeaways and Current Documentation

- **`copyOf` is a data-contract decision before an optimization decision.** It provides an unmodifiable snapshot from the source, yet does not deep-copy elements.
- **`Collections.unmodifiableXxx` is an unmodifiable view** that still normally sees source changes; it cannot replace a snapshot if consumers require fixed contents.
- **`List.of`/`Set.of`/`Map.of`** fit when values are known directly, avoiding building an unnecessary intermediate mutable collection.
- **Reuse is a possibility, not a guarantee on identity or allocation.** Never rely on `==` or implementation details to prove whether `copyOf` allocated.
- **Reduce repeated copying** by creating snapshots at data ownership boundaries and returning the published snapshot when appropriate.
- **Set and Map carry distinct costs and contracts**: Set deduplicates elements, Map organizes mapping pairs, `copyOf` factories reject `null`, and Set/Map iteration orders are not guaranteed.
- **Benchmark the right problem** with JMH/JFR and realistic workloads; do not trade correctness for fewer allocations.

References:

- [Java SE 17 — `List.of`, `List.copyOf`, and Unmodifiable Lists](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html)
- [Java SE 17 — `Set.copyOf`, Unmodifiable Sets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html)
- [Java SE 17 — `Map.copyOf`, Unmodifiable Maps](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)
- [Java SE 17 — `Collections.unmodifiableList` and `unmodifiableMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html)
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/)
- [Java SE 17 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/17/jfapi/java.flightrecorder/module-summary.html)

**Conclusion:** When designing read-only data, first establish **who owns the source, whether data must stay fixed after publication, whether elements are mutable, what the read/write frequency is, and how long snapshots live**. Only after satisfying that contract should you choose `copyOf`, `of` factories, views, or reuse mechanisms, and then measure allocation cost and performance on real workloads.

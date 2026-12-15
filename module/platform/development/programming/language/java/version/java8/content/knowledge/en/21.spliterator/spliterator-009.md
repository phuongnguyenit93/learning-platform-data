# Late-Binding, Fail-Fast, and Concurrent Sources in Spliterator (Java 8)

> **Scope:** `java.util.Spliterator`, source *binding* timing, structural modification detection (*fail-fast*), and traversing sources designed for concurrent access (*concurrent sources*). The following concepts and APIs originated in Java 8 and **remain applicable in modern JDKs**. Read according to each source type's contract; never rely on “it worked when I tried it” in a data race scenario.

## 1. Lesson objectives

After this lesson, you will be able to:

1. Explain why `Spliterator` has two jobs: **traversal** and **partitioning** for Streams/parallel Streams.
2. Distinguish **late-binding** from early-binding, and state the actions that can cause a Spliterator to bind to its source.
3. Understand **fail-fast as a best-effort bug-detection mechanism**, not a synchronization contract or guarantee to throw an exception.
4. Compare `ArrayList`, `CopyOnWriteArrayList`, and `ConcurrentHashMap` in terms of data capture timing, source mutability, consistency, and characteristics.
5. Choose a safe traversal strategy per requirements: **stable and ordered** data, **snapshot**, or **concurrently modifiable**.
6. Write tests that do not depend on observed element order or counts while concurrent updates are in progress.

## 2. What is Spliterator, and how does it differ from Iterator?

`Spliterator<T>` is an element traversal interface designed with added **work-splitting** capability. Its name combines *split* and *iterator*. Java Streams can use a source's Spliterator to divide work across multiple workers.

Three fundamental methods:

```java
boolean tryAdvance(Consumer<? super T> action);

void forEachRemaining(Consumer<? super T> action);

Spliterator<T> trySplit();
```

- `tryAdvance(action)` attempts to pass **one** remaining element to the action, returning `true` if one existed and `false` when exhausted.
- `forEachRemaining(action)` traverses remaining elements; it may take advantage of faster bulk traversal than stepping one by one.
- `trySplit()` attempts to split off part of the source into a new Spliterator for independent processing; it may return `null` if unable/unwilling to split.

Illustrative example:

```java
List<Integer> input = Arrays.asList(10, 20, 30, 40);
Spliterator<Integer> remainder = input.spliterator();
Spliterator<Integer> prefix = remainder.trySplit();

List<Integer> result = new ArrayList<>();
if (prefix != null) {
    prefix.forEachRemaining(result::add);
}
remainder.forEachRemaining(result::add);
// When ORDERED, split returns a strict prefix if splitting succeeds.
// result contains all 4 elements in encounter order in this example.
```

Not every Spliterator splits evenly; `trySplit()` is allowed to return `null`. A Spliterator is normally used for **a single traversal/computation**: never expect to call it again after consumption and retrieve the initial data.

**Important:** Spliterators are generally **not guaranteed to be thread-safe on the Spliterator object itself**. A parallel program should hand each split-off part to one worker at a time; never let two threads call `tryAdvance`/`trySplit` concurrently on the same instance without an explicit contract.

## 3. Binding: when does a Spliterator attach to its source?

**Binding** is the moment a Spliterator fixes the scope/elements of the source it will traverse (per the implementation's policy). It is not synonymous with copying all the data.

### 3.1. Late-binding

A **late-binding** Spliterator defers binding to the source until **one of these moments**:

- starting traversal, e.g., `tryAdvance` or `forEachRemaining`;
- the first split via `trySplit`;
- the first query of **estimated element count**, e.g., `estimateSize()` or a method that may rely on that estimate.

Before binding, valid modifications to the source can be reflected in subsequent traversal. After binding, structural modifications on a non-concurrent source normally become **structural interference**, potentially causing `ConcurrentModificationException` or undefined results.

Classic example: **`ArrayList.spliterator()` is late-binding and fail-fast** per Javadoc.

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));

Spliterator<String> spliterator = values.spliterator();
values.add("C"); // Modify source BEFORE first traversal/split/size estimate.

List<String> seen = new ArrayList<>();
spliterator.forEachRemaining(seen::add);

// With ArrayList: seen = [A, B, C].
```

Modifying the source **before binding starts** in the example above is why `C` is observed. Never take this result to imply you can mutate an `ArrayList` **while** traversing it.

### 3.2. When can something that looks “untraversed” already bind?

`estimateSize()` is not merely a harmless metadata read on every late-binding Spliterator. The `Spliterator` documentation states that **the first query of estimated size** can itself be the point of binding.

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
Spliterator<String> spliterator = values.spliterator();

long size = spliterator.estimateSize(); // May lock in the binding point.
// Do not add/remove elements and expect the spliterator to reflect the new list.
```

For `ArrayList`, calling `estimateSize` captures the required fence/size; if you subsequently call `values.add("C")` and traverse, that is structural modification after binding. **Do not write tests expecting all 3 elements to be traversed** in this case.

Do not assume a single fixed list of binding methods for every Spliterator: non-late-binding implementations follow different policies; read the Javadoc of **the specific source**.

### 3.3. Early-binding / non-late-binding

A **non-late-binding** Spliterator binds to the source upon creation or on its first method call, depending on its contract. It may not reflect modifications made between Spliterator creation and the start of traversal.

Two distinct examples to differentiate:

- `CopyOnWriteArrayList.spliterator()` provides a **snapshot at Spliterator creation time**. It is not a live view of later updates.
- Factories in `Spliterators` taking a **pre-existing Iterator**, such as `Spliterators.spliterator(iterator, size, flags)`, are documented as **not late-binding**. The Iterator may carry its own fail-fast policy.

**Do not equate early-binding with fail-fast**: they are independent concepts. Early-binding concerns **when the source is fixed**, whereas fail-fast concerns **detecting structural modification**.

## 4. Fail-fast: error detection, not data protection

A **fail-fast** Spliterator attempts to detect that the source has been **structurally modified** after binding and throw `ConcurrentModificationException`.

For `ArrayList`, structural modifications are typically `add`, `remove`, and operations changing size/structure. Calling `set(index, value)` is ordinarily not a structural modification, though threads still must not race updating element contents without synchronization.

### 4.1. Why is it called *best-effort*?

- Detection depends on implementation and cannot turn every unsynchronized data race into a deterministic exception.
- `forEachRemaining` may check for structural modification **after invoking the action on multiple elements** rather than after each element.
- You might observe an exception, no exception, or unexpected results when a program violates non-interference.
- `ConcurrentModificationException` **does not replace locks, snapshots, concurrent collections, or required memory barriers**.

Consequently, the following claim is **false**: “If `stream().forEach(...)` runs without throwing `ConcurrentModificationException`, there is definitely no concurrency bug.”

### 4.2. Experiment intentionally illustrating interference

The snippet below is **for observation in a test environment only**, not a pattern for handling sources in applications:

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
Spliterator<String> sp = values.spliterator();

sp.estimateSize(); // Triggers binding on ArrayList.
values.add("C");   // Structural edit after binding: INVALID to rely on outcome.

try {
    sp.forEachRemaining(s -> {
        // Observation only; perform no business side effects.
    });
    System.out.println("Did not observe CME this time");
} catch (ConcurrentModificationException ex) {
    System.out.println("Observed CME this time");
}
```

**There is no guaranteed stdout** for this example. On a specific JDK's `ArrayList`, `CME` may be seen, yet **never treat that as a general guarantee**. Never use “try catching CME and then keep using the read data” to ensure integrity.

### 4.3. Non-interference in Streams

Per the Stream contract, lambdas running on non-concurrent sources must be **non-interfering** with the source collection, even in sequential pipelines:

```java
List<Integer> numbers = new ArrayList<>(Arrays.asList(1, 2, 3));

// WRONG: mutating the collection acting as the stream's own source.
numbers.parallelStream().forEach(numbers::remove);
```

Besides data-race risk, this snippet depends on `remove` overload resolution and is broken design. The right way is creating a new result or mutating the collection **after** the terminal operation finishes:

```java
List<Integer> filtered = numbers.stream()
        .filter(n -> n != 2)
        .collect(Collectors.toList());
// numbers remains [1, 2, 3]; filtered is [1, 3].
```

If elements must be removed from a live list, use an appropriate collection API **outside stream traversal** (such as `removeIf` under controlled access), never mutate the source from inside the pipeline's own lambdas.

## 5. Characteristics help explain source capabilities

`Spliterator.characteristics()` is a bit set of properties, checkable via `hasCharacteristics(flags)`.

```java
Spliterator<String> sp = list.spliterator();

boolean ordered = sp.hasCharacteristics(Spliterator.ORDERED);
boolean sized = sp.hasCharacteristics(Spliterator.SIZED);
boolean concurrent = sp.hasCharacteristics(Spliterator.CONCURRENT);
boolean immutable = sp.hasCharacteristics(Spliterator.IMMUTABLE);
```

| Flag | Practical meaning |
| --- | --- |
| `ORDERED` | Has a defined encounter order; `trySplit` (if successful) returns a strict prefix |
| `DISTINCT` | Encountered elements are unique by `equals` |
| `SORTED` | Elements follow a defined comparison order, with a valid comparator |
| `SIZED` | `estimateSize` gives exact size under conditions specified by the contract |
| `SUBSIZED` | Further split parts also satisfy `SIZED` |
| `NONNULL` | Source yields no `null` elements |
| `IMMUTABLE` | Traversal source cannot be structurally modified during traversal |
| `CONCURRENT` | Source can be safely modified by multiple threads without external synchronization, per source policy |

**There are no standard flags named `LATE_BINDING` or `FAIL_FAST`.** Check the implementation's Javadoc to learn binding timing and interference detection; these cannot be fully inferred from `characteristics()` alone.

**Especially important:**

- `CONCURRENT` describes a **source** allowing concurrent edits; it **does not** make a single `Spliterator` instance safe for multiple threads to call traversal methods on simultaneously.
- A Spliterator's `IMMUTABLE` does not necessarily forbid calling `add` on the public Collection object; for `CopyOnWriteArrayList`, the snapshot traversed by the Spliterator never changes, while the collection still supports `add` by creating a new array version.
- `IMMUTABLE` applies to the **structure of elements in the traversal source**, not making referenced objects deeply immutable. If elements are mutable objects, their fields can still change via other concurrent mechanisms.
- A top-level Spliterator should not report both `CONCURRENT` and `IMMUTABLE`, or both `CONCURRENT` and `SIZED`; those are inconsistent combinations per the general specification. Exceptions for certain sub-spliterators are documented in Javadoc.

## 6. Comparing three common sources

| Source | Core policy | Relevant characteristics | Updates during traversal |
| --- | --- | --- | --- |
| `ArrayList` | **Late-binding, best-effort fail-fast** | `ORDERED`, `SIZED`, `SUBSIZED` | Must not arbitrarily modify structure during traversal; do not rely on CME for correctness |
| `CopyOnWriteArrayList` | **Snapshot at Spliterator creation** | `IMMUTABLE`, `ORDERED`, `SIZED`, `SUBSIZED` | Collection can be updated; old Spliterator sees snapshot, not new changes |
| `ConcurrentHashMap.keySet()` | **Weakly consistent** | `CONCURRENT`, `DISTINCT`, `NONNULL` | Concurrent updates allowed; traversal may observe partial updates, no consistent snapshot guarantee |

### 6.1. ArrayList: stable results when no concurrent writers exist

As long as data is not modified while the Stream executes, it is completely valid to use:

```java
List<Integer> numbers = new ArrayList<>(Arrays.asList(1, 2, 3, 4));

int total = numbers.parallelStream()
        .mapToInt(Integer::intValue)
        .sum();
// total == 10; source is unmodified during processing.
```

**Parallel streams do not require ArrayList to be a concurrent collection.** The requirement is that no other code modifies the source while the terminal operation runs, and processing functions are stateless/non-interfering.

### 6.2. CopyOnWriteArrayList: snapshot view

`CopyOnWriteArrayList` copies its backing array on structural edits. Its Spliterator/iterator sees the snapshot existing at creation time:

```java
CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>(
        Arrays.asList("A", "B"));

Spliterator<String> snapshot = names.spliterator();
names.add("C");

List<String> seen = new ArrayList<>();
snapshot.forEachRemaining(seen::add);

// seen = [A, B].
// names is currently = [A, B, C].
```

Snapshots suit read-heavy, write-rare workloads or cases needing a stable view at Spliterator creation time. However, **each write can incur a copy cost**, so it is not an optimal replacement for frequently written lists.

**Note:** The snapshot is a **copy of the reference array**, not a deep copy of objects; if inner objects are mutable, separate thread-safety design is still required for object state.

### 6.3. ConcurrentHashMap: weak consistency

`ConcurrentHashMap` permits `put`, `remove`, and queries from multiple threads per its concurrent contract. The Spliterator obtained from `keySet()` has `CONCURRENT`, `DISTINCT`, `NONNULL` and is **weakly consistent**.

```java
ConcurrentHashMap<String, Integer> counters =
        new ConcurrentHashMap<>();
counters.put("A", 1);
counters.put("B", 2);

Spliterator<String> keys = counters.keySet().spliterator();

boolean concurrent = keys.hasCharacteristics(Spliterator.CONCURRENT);
// true
```

Suppose another thread calls `put("C", 3)` or `remove("A")` **during traversal**:

- The Spliterator can continue traversing without throwing `ConcurrentModificationException`.
- Results **may or may not reflect** some concurrent updates.
- Never interpret traversal output as an atomic snapshot of the **entire Map at one exact instant**.
- A stream sum/count may reflect a mixed state if values change concurrently.

This is the key difference between **thread-safe traversal** and **transactional snapshot**. A report needing globally consistent totals must use an appropriate consistency approach (quiescence/locking/coordinated snapshot, versioned sync, or storage transactions) instead of assuming `ConcurrentHashMap.parallelStream()` guarantees a snapshot.

**Terminology warning:** Documentation should avoid using “fail-safe iterator” as a standard API term. Two clearer descriptions are **snapshot traversal** (`CopyOnWriteArrayList`) and **weakly consistent traversal** (`ConcurrentHashMap`); these are distinct models.

## 7. Complete compilable and runnable program

This example illustrates all three mechanisms **without creating an actual race**, ensuring deterministic stdout:

1. `ArrayList`: create Spliterator, add an element **before binding**, then traverse and see the new element.
2. `CopyOnWriteArrayList`: create snapshot Spliterator, update the collection, then traverse the **old snapshot**.
3. `ConcurrentHashMap`: check the `CONCURRENT` characteristic, traverse keys with **no writers**, and compare a parallel sum.

For deterministic output, Map keys are sorted via `Collections.sort` **after** traversal; this does not mean `ConcurrentHashMap` guarantees key traversal order.

**Create file `SpliteratorSourcesDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Spliterator;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;

public class SpliteratorSourcesDemo {
    public static void main(String[] args) {
        ArrayList<String> arrayList = new ArrayList<>(
                Arrays.asList("A", "B"));

        // Late-binding: no traversal, split, or estimateSize call yet.
        Spliterator<String> late = arrayList.spliterator();
        arrayList.add("C"); // Valid modification before Spliterator binds.

        List<String> lateSeen = new ArrayList<>();
        late.forEachRemaining(lateSeen::add);

        CopyOnWriteArrayList<String> cow = new CopyOnWriteArrayList<>(
                Arrays.asList("A", "B"));

        // Snapshot is captured when the Spliterator is created.
        Spliterator<String> snapshot = cow.spliterator();
        cow.add("C");

        List<String> snapshotSeen = new ArrayList<>();
        snapshot.forEachRemaining(snapshotSeen::add);

        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();
        map.put("A", 1);
        map.put("B", 2);

        Spliterator<String> concurrent = map.keySet().spliterator();
        List<String> keysSeen = new ArrayList<>();
        concurrent.forEachRemaining(keysSeen::add);

        // Sorted solely for reproducible output comparison.
        Collections.sort(keysSeen);

        boolean arrayListOrdered = arrayList.spliterator()
                .hasCharacteristics(Spliterator.ORDERED);
        boolean snapshotImmutable = cow.spliterator()
                .hasCharacteristics(Spliterator.IMMUTABLE);
        boolean mapConcurrent = map.keySet().spliterator()
                .hasCharacteristics(Spliterator.CONCURRENT);

        // No concurrent writers in this example, so sum is stable.
        int parallelSum = map.values().parallelStream()
                .mapToInt(Integer::intValue)
                .sum();

        System.out.println("ArrayList before binding: " + lateSeen);
        System.out.println("CopyOnWrite snapshot: " + snapshotSeen);
        System.out.println("CopyOnWrite current: " + cow);
        System.out.println("ConcurrentMap keys: " + keysSeen);
        System.out.println("ArrayList ORDERED: " + arrayListOrdered);
        System.out.println("CopyOnWrite IMMUTABLE: " + snapshotImmutable);
        System.out.println("ConcurrentMap CONCURRENT: " + mapConcurrent);
        System.out.println("ConcurrentMap sum (no writers): " + parallelSum);

        if (!lateSeen.equals(Arrays.asList("A", "B", "C"))
                || !snapshotSeen.equals(Arrays.asList("A", "B"))
                || !cow.equals(Arrays.asList("A", "B", "C"))
                || !keysSeen.equals(Arrays.asList("A", "B"))
                || !arrayListOrdered || !snapshotImmutable
                || !mapConcurrent || parallelSum != 3) {
            throw new AssertionError("Incorrect Spliterator result");
        }
        System.out.println("Checks passed.");
    }
}
```

Run on JDK 17+; `--release 8` ensures no syntax/APIs introduced in Java 9+ are used:

```bash
javac --release 8 SpliteratorSourcesDemo.java
java SpliteratorSourcesDemo
```

**Stdout (verified on OpenJDK 24):**

```text
ArrayList before binding: [A, B, C]
CopyOnWrite snapshot: [A, B]
CopyOnWrite current: [A, B, C]
ConcurrentMap keys: [A, B]
ArrayList ORDERED: true
CopyOnWrite IMMUTABLE: true
ConcurrentMap CONCURRENT: true
ConcurrentMap sum (no writers): 3
Checks passed.
```

**Why didn't the example actively mutate ConcurrentHashMap during traversal?** Because doing so makes the observed key list nondeterministic; there would be no single fixed stdout across thread schedules. The lesson uses `hasCharacteristics` to verify source policy and uncontended traversal to demonstrate properties, while writer contention was explained earlier.

## 8. Three easily confused data states

### 8.1. Modifying before a terminal stream operation begins

With a Stream created from a standard `ArrayList` (well-behaved, late-binding source), modifying the list **before** the terminal operation is normally reflected when the stream begins processing:

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
Stream<String> pipeline = values.stream().map(String::toLowerCase);

values.add("C"); // Before terminal operation.
List<String> result = pipeline.collect(Collectors.toList());
// result = [a, b, c]
```

This does not conflict with non-interference: the source edit occurred **before** the stream began terminal execution. For **custom Spliterators** with different binding policies or after calling `spliterator()` on the stream itself, check the specific contract.

### 8.2. Modifying after starting traversal of a non-concurrent source

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));

values.parallelStream().forEach(value -> {
    // Do not modify values itself here.
});
```

If another writer or an action modifies `values` while the terminal operation runs, you have created structural interference. Never trust the outcome, even if no CME is observed.

### 8.3. Modifying while traversing a concurrent source

```java
ConcurrentHashMap<String, Integer> map = new ConcurrentHashMap<>();
map.put("A", 1);

// Source permits traversal concurrently with valid update operations.
// However, an aggregate result during updates is not an atomic snapshot.
int observed = map.values().parallelStream()
        .mapToInt(Integer::intValue)
        .sum();
```

Traversing `ConcurrentHashMap` in the presence of writers is designed to be safe per the source's policy; **business consistency of the sum** still depends on application requirements. Distinguish “no structural corruption of the collection” from “sum reflecting a single point in time”.

## 9. Application design: choosing the right source

| Requirement | Design option to consider | What must NOT be assumed |
| --- | --- | --- |
| Single-pass `ArrayList` traversal, no writers during computation | Use `stream()`/`parallelStream()`; do not mutate source in terminal op | “Parallel” automatically protects the source |
| Need a small/independent snapshot prior to traversal | Copy under appropriate coordination, then traverse the copy | `new ArrayList<>(sharedList)` is always safe with unsynchronized writers |
| Many reads, few writes; want snapshot traversal | `CopyOnWriteArrayList` when workload fits | Snapshot auto-updates after creation |
| Many concurrent Map updates, only need near-current observation | `ConcurrentHashMap` and weakly consistent traversal | Entire result is an atomic snapshot |
| Financial/inventory reports needing a consistent snapshot | Use properly designed snapshot/transaction/lock/versioning | `ConcurrentHashMap` or `parallelStream` suffices for exactness |
| Custom source used with Stream | Provide Spliterator with clear binding/interference policy; or Supplier creating Spliterator at terminal start | Every custom Spliterator is late-binding/fail-fast |

**Practical suggestion:** For most read-only work, the easiest-to-control approach is preparing/stabilizing the source before opening a terminal operation, using only stateless lambdas, and collecting new results instead of mutating the source. Switch to concurrent collections only when **genuine concurrent updates exist**, not merely because `parallelStream()` is used.

### 9.1. Why isn't an “unmodifiable view” necessarily a snapshot?

`Collections.unmodifiableList(backing)` blocks modifications through the **view**, yet does not stop another holder of `backing` from calling `add`/`remove`. Therefore the view does not guarantee the source stays unchanged during traversal.

```java
List<String> backing = new ArrayList<>(Arrays.asList("A", "B"));
List<String> view = Collections.unmodifiableList(backing);

backing.add("C");
// view also reflects "C", because it wraps backing rather than copying.
```

If an independent copy is needed, design the capture moment and writer synchronization properly; “just using a read-only API” does not replace structural data stability.

### 9.2. Can concurrent sources be processed with parallel Streams?

**Yes**, provided all of the following hold simultaneously:

- The source/iterator/spliterator supports the appropriate concurrent update policy.
- Lambdas in the pipeline are stateless and safe with any shared state they actually touch.
- Reductions/collectors satisfy their rules (associativity/identity and thread safety if a concurrent collector).
- You accept the consistency level the source offers. If business requirements demand a global “snapshot point”, do not use weakly consistent outputs as settlement numbers.

**A CONCURRENT Spliterator is not a CONCURRENT Collector.** They are two different concepts: one belongs to the **source** (allowing source edits during traversal), while the other belongs to the **result-merging mechanism** (workers can accumulate into the result container per collector contract). Do not conflate them.

## 10. When implementing a custom Spliterator

Most application code should use `collection.spliterator()`, `Arrays.spliterator(...)`, Streams from collections, or existing library APIs. Implement Spliterator directly only when building **a custom data source/structure**.

Important tasks:

1. Clearly define **binding policy**: snapshot/early-binding, late-binding, or concurrent source.
2. Document and handle **structural interference** unless declaring `IMMUTABLE` or `CONCURRENT`.
3. Declare only flags genuinely satisfied: never attach `SIZED` when you cannot promise element count per contract.
4. Ensure `trySplit()` never lets two child Spliterators traverse the same element twice unless the source type allows it.
5. If `ORDERED`, the split-off part must represent a **strict prefix**.
6. Never let two threads operate on the same Spliterator instance unless the implementation explicitly provides synchronization.
7. Test empty, single-element, multi-element, unbalanced splits, action exceptions, and mutations per documented policy.

Regarding `Spliterators` factories:

- `Spliterators.spliterator(collection, characteristics)` is a **late-binding** helper backed by a collection.
- `Spliterators.spliterator(iterator, size, characteristics)` wraps an **already existing** Iterator, is **not late-binding**, and inherits fail-fast if the Iterator has it.
- `Spliterators.spliteratorUnknownSize(iterator, characteristics)` has no fixed size estimate; never attach `SIZED` without basis.

This explains why you cannot inspect flags and assume “every Spliterator from an Iterator is late-binding”. The factory and argument type matter.

**With `StreamSupport.stream(...)`:** When a custom Spliterator is neither `IMMUTABLE`, `CONCURRENT`, nor late-binding, consider the overload taking **`Supplier<? extends Spliterator<T>>`**, so the source is created close to when the terminal operation starts. Pass `characteristics` matching the Spliterator the supplier creates; never misdeclare characteristics to “speed up”.

## 11. Common mistakes to avoid

| Claim / practice | Why is it wrong? | Replace with |
| --- | --- | --- |
| “Once Spliterator is created, data is locked” | Late-binding may not have bound to source yet | Check binding timing per implementation |
| “Calling `estimateSize()` before traversal has no effect” | Can trigger binding | Do not query size if you still want time to modify source pre-binding |
| “Fail-fast always throws CME on a race” | Detection is best-effort only | Use synchronization or concurrent/snapshot sources |
| “No CME means it is safe” | Not proof of memory visibility or valid results | Establish non-interference and data-race freedom |
| “CME aborts before any side effects” | `forEachRemaining` may check after actions already ran | Never gate irreversible transactions/side effects on CME |
| “ConcurrentMap traversal is a full-Map snapshot” | Weak consistency may see a mixed set of updates | Snapshot/transaction/coordination if consistency is needed |
| “CopyOnWriteArrayList is an immutable collection” | Collection still allows add/remove; old Spliterator holds snapshot | Distinguish immutable traversal from mutable container |
| “CONCURRENT lets two threads share one Spliterator” | Flag describes source, not instance thread safety | Split Spliterators and hand to individual workers |
| “ArrayList.parallelStream() is always unsafe” | With no writers, parallel traversal is valid | Keep source stable throughout terminal op |
| “Just calling `unmodifiableList` prevents races” | View can still reflect backing list mutated elsewhere | Capture coordinated copy or lock |
| “Using `forEach(list::add)` on the source list itself” | Structural interference and potential data race | Build result collection via collector |
| “Concurrent collection means exact parallel sum at one instant” | Source provides no atomic snapshot | Design explicit consistency criteria |

## 12. How to test properly?

### 12.1. Testing deterministic behavior

For `ArrayList`, verify edits **before binding** are reflected and avoid mutating once traversal begins.

For `CopyOnWriteArrayList`, verify a Spliterator created prior to an update still sees the old snapshot while the current collection contains the new data.

For `ConcurrentHashMap`, verify the `CONCURRENT` characteristic and contracted properties (e.g., non-`null` keys). With **no concurrent writers**, asserting stable output values remains appropriate.

### 12.2. Testing during concurrent updates

If intentionally running multiple writers and readers in a test, **do not assert a specific observed list** or an exact count matching a changing milestone; weak consistency does not promise that. Instead:

- Verify absence of structural corruption and invariants promised by the source.
- Verify concurrent read/write operations obey the collection's contract.
- If an exact milestone result is required, quiesce writers or capture a snapshot via a designed coordination mechanism and assert on the snapshot.
- Use stress tests to uncover races, yet **never** treat “1000 runs without errors” as proof of thread safety.

**Never write unit tests requiring `ConcurrentModificationException` after every structural modification.** Fail-fast is best-effort; application correctness must not depend on whether an exception fires under a data race.

## 13. Self-practice questions

1. Does `ArrayList.spliterator()` bind to the source immediately when `spliterator()` is called? — **Not necessarily**; it is a late-binding Spliterator.
2. What are three triggers that typically cause a late-binding Spliterator to bind? — **Traversal, splitting, or the first size estimate query**.
3. Can `ArrayList.parallelStream()` be used when no thread modifies the source while the terminal operation runs? — **Yes**, if lambdas do not interfere with the source and any other shared state is safe.
4. If after `estimateSize()` you call `list.add(...)` and then traverse, why must you not assert all new elements will be seen? — Because querying size may **have already bound** the source, making subsequent edits structural interference.
5. Why is `ConcurrentModificationException` not a synchronization tool? — Because fail-fast is **best-effort**, offers no detection-timing guarantee, and establishes no data consistency policy.
6. `CopyOnWriteArrayList` has `C` added after a Spliterator was created; will the old Spliterator see `C`? — **No**, it traverses the snapshot from creation time.
7. Which characteristic on `ConcurrentHashMap.keySet().spliterator()` indicates traversal is allowed in the presence of writers? — **`CONCURRENT`**.
8. Does `CONCURRENT` allow two threads to call `tryAdvance` on the same instance? — **No**; it does not make the Spliterator instance itself thread-safe.
9. Why might summing values of a `ConcurrentHashMap` while writers are updating data not match the sum at any single consistent instant? — Because traversal is **weakly consistent**, not an atomic snapshot.
10. When should you prefer a snapshot over weakly consistent traversal? — When business requirements demand **one stable dataset** for the entire computation.

## Standard references (still applicable)

- [Oracle Java SE 25 — `Spliterator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html): binding, structural interference, best-effort fail-fast, characteristics, and thread confinement.
- [Oracle Java SE 25 — `ArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html): late-binding/fail-fast `spliterator()` and source modification constraints.
- [Oracle Java SE 25 — `CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshots and `IMMUTABLE`.
- [Oracle Java SE 25 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): weakly consistent spliterators of keySet/values/entrySet and `CONCURRENT`.
- [Oracle Java SE 25 — `java.util.stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): non-interference, terminal operations, parallel streams, and concurrent sources.
- [Oracle Java SE 25 — `Spliterators`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterators.html): distinguishing Collection-backed vs. Iterator-backed factories regarding binding.

**Conclusion:** **Late-binding** defers fixing source bounds until traversal is needed; **fail-fast** detects interference only **best-effort**; **concurrent sources** permit concurrent updates under a specific consistency model; and **snapshots** preserve a stable point-in-time capture. For a correct Stream/Spliterator program, establish **binding timing, data consistency guarantees, and source mutation rules** before thinking about parallelization or performance tuning.
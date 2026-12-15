# Spliterator: SIZED, SUBSIZED, IMMUTABLE, and CONCURRENT

`Spliterator<T>` is an interface used to **traverse** and **split a source of elements into parts** (via `trySplit()`), helping libraries such as Java Stream organize both sequential and parallel processing. From Java 8 to modern Java, this interface provides a set of flags (*characteristics*) describing commitments about **size**, **splittability**, **source stability**, and **concurrent source modification**.

Four flags to understand properly:

- `SIZED`: knows the **exact element count** within the API's conditions, prior to traversal/splitting.
- `SUBSIZED`: child Spliterators created by `trySplit()` also have exact size information.
- `IMMUTABLE`: **the element source being traversed** cannot be structurally modified during traversal.
- `CONCURRENT`: the source can be structurally modified **safely by multiple threads**, according to a consistency policy published by the source.

These are four flags of **Spliterator**, not four auto-activation modes of `parallelStream()`. Declaring incorrect flags when implementing a custom Spliterator can cause algorithms relying on those flags to make wrong decisions or produce results not guaranteed by the API.

## 1. Reading flags and size from the API

Commonly used methods:

~~~java
int flags = spliterator.characteristics();

boolean sized =
        spliterator.hasCharacteristics(Spliterator.SIZED);

boolean sizedAndSubsized =
        spliterator.hasCharacteristics(
                Spliterator.SIZED | Spliterator.SUBSIZED);

long estimate = spliterator.estimateSize();
long exactOrMinusOne = spliterator.getExactSizeIfKnown();
~~~

This is an **illustrative code snippet**, assuming `spliterator` already has type `Spliterator<?>` and `java.util.Spliterator` is imported.

- `characteristics()` returns a **bitmask**. Constant values of `Spliterator` are combined with the bitwise OR operator `|`.
- `hasCharacteristics(mask)` returns true when the object has **all requested bits**. Thus `hasCharacteristics(SIZED | SUBSIZED)` checks both flags simultaneously.
- `estimateSize()` returns an estimated count; if the size is unknown or too expensive to compute, it may return `Long.MAX_VALUE`.
- `getExactSizeIfKnown()` by default returns `estimateSize()` if `SIZED` is present, and `-1` if `SIZED` is absent. A value of `-1` **does not mean the source is empty**.
- A Spliterator can have multiple flags, e.g., `ORDERED` alongside `SIZED` and `SUBSIZED`. Flags not listed here are not forbidden; this lesson simply focuses on the four stated flags.

**Important note:** A Spliterator is meant for **one-time source consumption**, not a collection that can be reread at will. `tryAdvance()` and `forEachRemaining()` consume elements; `trySplit()` splits part of the source into another Spliterator. Check size and flags at the appropriate time, before starting traversal if you intend to use them as preconditions.

## 2. SIZED: knowing initial size, not just a “plausible estimate”

`Spliterator.SIZED` states that the `estimateSize()` value before the Spliterator is traversed or split represents a **finite and exact size** of the elements that will be encountered in a full traversal, **assuming the source is not structurally modified**.

For example, an `ArrayList` holding four elements: a Spliterator over the list typically has `SIZED`; `getExactSizeIfKnown()` initially returns 4. For a dynamic source whose generated element count is unknown, never declare `SIZED` merely because you computed an approximate estimate.

Distinguish:

~~~text
SIZED:
  "I know the exact number of elements a full traversal will encounter,
   provided the source is not structurally modified."

Without SIZED:
  "I can provide an estimate, but I do not commit to an exact count."
~~~

### 2.1. What is and is not guaranteed?

- `SIZED` **says nothing on its own** about element order, source mutability, or thread safety.
- `SIZED` **is not synonymous** with `SUBSIZED`; the initial source may know its exact count while split branches cannot know theirs exactly.
- Guarantees on `estimateSize()` also depend on whether the Spliterator **has already been partially traversed or split**. With `SIZED` but not `SUBSIZED`, do not assume every branch after `trySplit()` is also exact.
- If the source is structurally modified contrary to contract, relying on the initial size is unsafe.
- Do not infer that `SIZED` must be fast or allow modifying the collection during traversal. It is a **commitment about element count**, not a performance or synchronization guarantee.

### 2.2. Relationship with `Stream.count()`

A Stream with a `SIZED` source and pipeline steps that do not change element counts can be optimized to compute `count()` **without executing every intermediate operation**. For instance, do not use `peek` or `map` for logging/counting and assume they will always be called when the terminal operation is `count()`.

~~~java
long count = java.util.List.of(10, 20, 30).stream()
        .peek(x -> System.out.println("seen " + x))
        .count();
~~~

This snippet is placed inside a method. `count` returns `3`; **there is no guarantee three `seen` lines will be printed**. Stream optimizations are permitted to skip callbacks that do not affect the result. By contrast, after a `filter`, the remaining element count can no longer be known strictly from source size; in standard JDK implementations, a filtering pipeline's Spliterator does not report `SIZED`.

**Do not treat the source Spliterator's characteristics and those after every intermediate operation as identical.** Flags describe each specific Spliterator at the point of use.

## 3. SUBSIZED: exact size preserved across splits

`Spliterator.SUBSIZED` guarantees that **every Spliterator produced by `trySplit()`**, including direct children and deeper descendants, also reports `SIZED` and `SUBSIZED`. Therefore:

- **Having `SUBSIZED` requires having `SIZED`**. An implementation reporting `SUBSIZED` without `SIZED` is **inconsistent**.
- **Having `SIZED` does not require having `SUBSIZED`**. A structure may know its total element count without knowing the exact count in each branch after splitting.
- For a stable source, before partial traversal, when a `SUBSIZED` Spliterator splits into a child branch and a remainder, the sum of their `estimateSize()` values **equals the pre-split size**.

Example:

~~~text
Initially: [10, 20, 30, 40]  (SIZED + SUBSIZED), size = 4
trySplit:
  prefix branch: [10, 20]    size = 2
  remainder:     [30, 40]    size = 2
  total: 2 + 2 = 4
~~~

This is an **illustrative model of a single split**, not a promise that every source and JDK version will always split right down the middle. For an `ORDERED` Spliterator, if `trySplit()` returns a non-null Spliterator, it must represent a **prefix** of the elements of the Spliterator being split.

### 3.1. Why is SUBSIZED useful?

When implementing parallel processing, exact size info on **each branch** helps estimate and partition work, and allocate buffers or output write positions appropriately. However, `SUBSIZED` **does not guarantee**:

- That split parts are equal in size or large enough to outweigh parallel overhead.
- That work per element has uniform cost.
- Automatic speedup when switching to `parallel()`.

A Spliterator with unbalanced splits can still perform poorly despite having `SUBSIZED`. Measure on real data rather than inferring speed from flag names.

### 3.2. SIZED without SUBSIZED

`HashSet` in common JDK implementations has a root Spliterator reporting `SIZED` but not `SUBSIZED`: it knows the set's total element count, without promising every split branch knows its exact size. Likewise, the Java API describes tree structures that may know the whole tree's size without knowing each subtree's exact size.

**Never use `getExactSizeIfKnown() == -1` on a child Spliterator as proof that it is empty.** To know actual elements, traverse/count appropriately.

## 4. IMMUTABLE: stable traversal source, not immutable objects

`Spliterator.IMMUTABLE` describes that the Spliterator's element source **cannot be structurally modified during traversal**, meaning elements in the traversed source are not added, removed, or replaced during that time.

Commonly confused points:

- **Does not mean every `T` object is immutable**. A Spliterator traversing mutable objects can have `IMMUTABLE` if the traversal source is stable.
- **Does not mean every collection owning the data is unmodifiable**. Some collections can be modified, while the Spliterator traverses an unchanging **snapshot**.
- **Does not mean the Spliterator itself is safe for multiple threads calling `tryAdvance()` concurrently**.
- **Does not mean `SIZED` or `SUBSIZED` is always present**; the four flags describe orthogonal aspects.

### 4.1. CopyOnWriteArrayList example

`CopyOnWriteArrayList` is a collection supporting multiple threads. However, its Spliterator works over a **snapshot** of an underlying array at the time the Spliterator was created; that snapshot is unaffected by later additions/removals and reports `IMMUTABLE`.

~~~java
java.util.concurrent.CopyOnWriteArrayList<String> list =
        new java.util.concurrent.CopyOnWriteArrayList<>(
                java.util.List.of("A", "B"));

java.util.Spliterator<String> snapshot = list.spliterator();
list.add("C");

java.util.List<String> seen = new java.util.ArrayList<>();
snapshot.forEachRemaining(seen::add);

System.out.println(seen); // [A, B]
System.out.println(list); // [A, B, C]
~~~

The code snippet above runs when placed in `main` (JDK 17+). Key point: **the collection can still change**, yet the *captured* data source the Spliterator traverses does not change. That is why the Spliterator reports `IMMUTABLE`, **not `CONCURRENT`**.

An unmodifiable list like `List.of(...)` also disallows adding/removing elements, yet you should still check the actual flag from the Spliterator if your library relies on it. Flags are not inferred solely from type names; read the documentation and call `hasCharacteristics(...)`.

## 5. CONCURRENT: source safely modified concurrently

`Spliterator.CONCURRENT` reports that **the element source** allows multiple threads to add, replace, or remove elements without external synchronization, **under a consistency policy documented by the provider**. This is a completely different concept from **running a Stream in parallel mode**.

Example: the Spliterator of `ConcurrentHashMap.keySet()` reports `CONCURRENT`. It can be traversed while the map is updated, without throwing `ConcurrentModificationException` by default. However, it is **not an immutable snapshot**: traversal results may reflect different states over the traversal period, and you must not assume every concurrent change will be observed consistently.

### 5.1. CONCURRENT does not mean freely sharing one Spliterator

The Java documentation explicitly states: **the Spliterator object itself is not expected to be thread-safe**. Multiple threads should not call `tryAdvance()`, `forEachRemaining()`, or `trySplit()` concurrently on **the same Spliterator object**. The framework's safety model is one thread operating on one Spliterator at a time; after `trySplit()`, different parts can be handed to different threads.

`CONCURRENT` speaks about **handling source modifications**, not permission to abandon Spliterator thread-confinement rules or arbitrarily mutate the data source.

### 5.2. Incompatible flag pairs on top-level Spliterators

Per the current Java contract, a **top-level** Spliterator should not simultaneously report:

1. `CONCURRENT` and `SIZED`: the source can change element count during traversal, so a finite size cannot be promised to stay exact. Some **sub-spliterators** may still report `SIZED` if the split-off part is stable and sized.
2. `CONCURRENT` and `IMMUTABLE`: a top-level traversal source cannot both allow structural modifications reflected during traversal and be immutable in the same sense. Snapshot-based sub-spliterators may report `IMMUTABLE`.

Reporting inconsistent combinations causes the API to **make no guarantee on results** for computations relying on them. It is not a way to “enable every optimization”.

### 5.3. Consistency policy must be checked separately

For concurrent collections, what matters is not merely the `CONCURRENT` flag, but also what the source documentation specifies regarding elements added/removed during traversal. For example, `ConcurrentHashMap` provides *weakly consistent* traversal: observed elements reflect state as of some point at or since iterator/spliterator creation, **without providing a frozen snapshot of the whole map**.

Therefore:

- If doing approximate statistics/monitoring where changing state is acceptable, a concurrent source may fit.
- If **strictly consistent point-in-time** results are required (reconciliation, payments, closing reports), actively take a snapshot or use proper synchronization/versioning; `CONCURRENT` does not supply that property on its own.
- Never write tests asserting that an element added *mid-traversal* is guaranteed to appear or guaranteed not to appear.

## 6. Runnable program: reading the four flags on real sources

Create file `SpliteratorCharacteristicsDemo.java`. The program uses Java 17+ for convenient `List.of` declarations, while the Spliterator flags date from Java 8. The example inspects four different sources, attempts to split a `SUBSIZED` Spliterator, and observes a snapshot.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Spliterator;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.stream.Stream;

public class SpliteratorCharacteristicsDemo {
    static void report(String name, Spliterator<?> spliterator) {
        System.out.printf(
                "%s: SIZED=%b SUBSIZED=%b IMMUTABLE=%b CONCURRENT=%b exact=%d%n",
                name,
                spliterator.hasCharacteristics(Spliterator.SIZED),
                spliterator.hasCharacteristics(Spliterator.SUBSIZED),
                spliterator.hasCharacteristics(Spliterator.IMMUTABLE),
                spliterator.hasCharacteristics(Spliterator.CONCURRENT),
                spliterator.getExactSizeIfKnown());
    }

    public static void main(String[] args) {
        List<Integer> list = new ArrayList<>(List.of(10, 20, 30, 40));
        Spliterator<Integer> original = list.spliterator();
        report("ArrayList", original);

        long sizeBefore = original.estimateSize();
        Spliterator<Integer> prefix = original.trySplit();
        if (prefix == null) {
            throw new AssertionError("Expected the list to split");
        }
        if (!prefix.hasCharacteristics(
                Spliterator.SIZED | Spliterator.SUBSIZED)) {
            throw new AssertionError("Split child must know its size");
        }

        long sizeAfter = prefix.getExactSizeIfKnown()
                + original.getExactSizeIfKnown();
        System.out.println("Split sizes add up: " + (sizeBefore == sizeAfter));

        Spliterator<Integer> set = new HashSet<>(
                List.of(1, 2, 3)).spliterator();
        report("HashSet", set);

        CopyOnWriteArrayList<String> copyOnWrite =
                new CopyOnWriteArrayList<>(List.of("A", "B"));
        Spliterator<String> snapshot = copyOnWrite.spliterator();
        report("CopyOnWrite", snapshot);
        copyOnWrite.add("C");
        List<String> seen = new ArrayList<>();
        snapshot.forEachRemaining(seen::add);
        System.out.println("Snapshot sees: " + seen);
        System.out.println("List now: " + copyOnWrite);

        ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
        map.put(1, "A");
        map.put(2, "B");
        report("CHM keys", map.keySet().spliterator());

        Spliterator<Integer> filtered = Stream.of(1, 2, 3, 4)
                .filter(x -> x % 2 == 0)
                .spliterator();
        System.out.println("Filtered SIZED: "
                + filtered.hasCharacteristics(Spliterator.SIZED));
        System.out.println("Filtered exact size: "
                + filtered.getExactSizeIfKnown());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 SpliteratorCharacteristicsDemo.java
java SpliteratorCharacteristicsDemo
~~~

One sample output on a current JDK:

~~~text
ArrayList: SIZED=true SUBSIZED=true IMMUTABLE=false CONCURRENT=false exact=4
Split sizes add up: true
HashSet: SIZED=true SUBSIZED=false IMMUTABLE=false CONCURRENT=false exact=3
CopyOnWrite: SIZED=true SUBSIZED=true IMMUTABLE=true CONCURRENT=false exact=2
Snapshot sees: [A, B]
List now: [A, B, C]
CHM keys: SIZED=false SUBSIZED=false IMMUTABLE=false CONCURRENT=true exact=-1
Filtered SIZED: false
Filtered exact size: -1
~~~

**Interpreting the output against the API contract:**

1. A standard `ArrayList` knows its size and can split into branches whose sizes are reported accurately; it does not report `IMMUTABLE` or `CONCURRENT`.
2. `Split sizes add up: true` verifies the known pre-split size equals the sum of the two post-split parts, regardless of whether the split was 2/2 or 1/3.
3. `HashSet` is observed as an example of a root that is `SIZED` but not `SUBSIZED` in the tested JDK. This is a property of that implementation; do not generalize it as an assumption for every custom Set.
4. `CopyOnWriteArrayList` reports `IMMUTABLE` on its snapshot Spliterator. After adding `"C"` to the collection, the previously created Spliterator traverses only `"A"` and `"B"`.
5. `ConcurrentHashMap.keySet()` reports `CONCURRENT` but not `SIZED`. `getExactSizeIfKnown()` returns `-1`; this **does not mean the map is empty** (in the example the map has two keys).
6. A `filter(...)` pipeline cannot know the remaining element count solely from the initial count; the Spliterator from the example pipeline does not report `SIZED` and `getExactSizeIfKnown()` returns `-1`.

The flag values shown in stdout are verified outputs for the Java implementations used in the example; when writing general library code, rely on the **Spliterator contract** and check actual flags rather than hard-coding flags for all third-party collections.

## 7. Differences between sequential and parallel traversal

`trySplit()` is the foundational mechanism for splitting work. A parallel stream does not require every Spliterator to split or split evenly; `trySplit()` may return `null` if splitting is impossible or unprofitable.

**SIZED/SUBSIZED aid partitioning:** known element counts assist planning and buffer optimization, though parallel results still depend on computation cost, implementation, core count, data, and whether encounter order must be maintained.

**IMMUTABLE reduces concern over structural interference:** a stable traversal source avoids the collection changing structure while the pipeline runs. Still, callbacks must follow Stream rules: typically **non-interfering** and **stateless**. A mutable object inside can still be updated by other application code; the flag does not govern object internals.

**CONCURRENT allows safe source modification:** yet the aggregate result of one pass over a changing source may not reflect a consistent snapshot. Running `parallel()` does not solve snapshot issues. For problems needing frozen data, define a consistency point beforehand.

**Never modify an ArrayList while a Stream is traversing it:** the Spliterator may fail-fast with `ConcurrentModificationException` on a *best-effort* basis, yet there is no guarantee it will always detect immediately or yield deterministic behavior if you interfere out of contract. Never use this exception as a correctness check.

## 8. Rules when implementing a custom Spliterator

When creating a custom Stream source from your own Spliterator (e.g., via `StreamSupport.stream(spliterator, parallel)`), declare `characteristics()` honestly. You need not report every flag; omitting a flag may miss an optimization, whereas **over-declaring an inaccurate flag** can violate the API contract.

### 8.1. Decision table

| Flag | Declare only when | Never infer |
|---|---|---|
| `SIZED` | Exact finite size per contract before traversal/splitting, with appropriately stable source | “I have a rough estimate, so it is SIZED” |
| `SUBSIZED` | Every direct/indirect child split continues knowing exact size and reporting both flags | “Root is SIZED so children must be SIZED” |
| `IMMUTABLE` | The element source used for traversal cannot be structurally altered during traversal | “Fields are final so the whole source is immutable” |
| `CONCURRENT` | Source supports safe concurrent structural edits with a documented traversal policy | “I am calling parallel(), so the source is CONCURRENT” |

### 8.2. Invariants to test

For a custom Spliterator, include at least the following checks:

- Verify `hasCharacteristics(...)` returns true for supported bits and **reports no false flags**.
- For `SIZED`, on an unmodified source, count elements during full traversal and compare against pre-traversal `estimateSize()`. Never turn an estimate into a commitment.
- For `SUBSIZED`, repeatedly call `trySplit()` along branches; check every child branch has `SIZED` and `SUBSIZED`. Before traversal, verify post-split branch sizes sum to the pre-split size.
- For `IMMUTABLE`, attempt modifying the collection *externally* (if the collection itself permits it), then verify the Spliterator's captured source or actual structure still meets the contract; do not check only flag names.
- For `CONCURRENT`, verify behavior under source modifications against the **documented policy**; do not assert that every newly added element must be seen.
- Test empty, single-element, very large, unsplittable sources, traversal after a split, and exception-interrupted cases.
- If only single-thread use per Spliterator is supported, do not write tests having multiple threads call concurrently on the same object and treat that as guaranteed behavior.

### 8.3. Common source-code errors

Wrong: setting every flag hoping to “optimize”:

~~~java
int flags = Spliterator.SIZED
        | Spliterator.SUBSIZED
        | Spliterator.IMMUTABLE
        | Spliterator.CONCURRENT;
~~~

This is an **anti-example**, not a flag set to use. Such a top-level Spliterator has inconsistent `CONCURRENT`/`SIZED` and `CONCURRENT`/`IMMUTABLE` pairs. If the source lacks exact sizing or a concurrent modification policy, the flags are even more wrong.

Right: choose only the flags matching the specific source, verified in implementation and tests; there is no “standard” bitmask for all Spliterators. `ORDERED`, `DISTINCT`, `NONNULL`, and `SORTED` also carry their own contracts if the implementation chooses to declare them.

## 9. Quick distinction through scenarios

**Scenario A — List known to have 1000 elements.** Can declare `SIZED` if counted accurately and the traversal source is undisturbed. Declare `SUBSIZED` only if every post-split Spliterator also knows exact size and continues honoring the contract.

**Scenario B — Copy-on-write list.** The collection can be modified, while an existing Spliterator holds a snapshot: `IMMUTABLE` applies to **the traversal source**, without asserting the collection is permanently locked.

**Scenario C — Concurrent map being updated.** `CONCURRENT` states the source handles structural edits safely; you have no right to interpret observed counts as a fixed point-in-time snapshot.

**Scenario D — Filtered stream.** Post-filter element count can differ from the source and is unknown upfront; do not expect `SIZED` to remain or `getExactSizeIfKnown()` to return source size.

**Scenario E — Speedup via parallel.** Having `SUBSIZED` often helps split work better, yet does not guarantee faster execution due to scheduling overhead and problem traits.

## 10. Self-practice exercises and answers

1. A Spliterator knows its root has 10,000 elements, yet after `trySplit()` each branch only has an estimate. Can it report `SIZED`? Should it report `SUBSIZED`?
2. A `CopyOnWriteArrayList` allows `add` while an already-created Spliterator reports `IMMUTABLE`. Why is there no contradiction?
3. If `getExactSizeIfKnown()` returns `-1`, can you conclude there are no elements? What must you do if you want the true count?
4. Does `CONCURRENT` mean the same Spliterator object can be called from 10 threads simultaneously? Distinguish “concurrent source” from “thread-safe spliterator”.
5. Why should a top-level Spliterator not simultaneously report `CONCURRENT` with `SIZED` or `IMMUTABLE`?
6. If a source is a `SIZED` `ArrayList` yet is structurally modified mid-traversal, is every run guaranteed to throw `ConcurrentModificationException`?

**Suggested answers:**

1. `SIZED` can fit the root if the root count is exact per contract; **do not** declare `SUBSIZED` because branches do not know exact sizes.
2. The Spliterator's snapshot does not change; the parent collection allocates a new array upon edits without mutating the snapshot being traversed.
3. No. `-1` indicates the API does not know an exact size via `SIZED`; you must traverse/count per source contract or use dedicated statistics data.
4. No. `CONCURRENT` describes the source; a Spliterator itself normally requires each object to be used by at most one thread at a time.
5. Because it promises contradictory properties: a source changing size during traversal while size stays exact, or a source simultaneously mutable and immutable under the same traversal model.
6. No. Fail-fast only detects interference on a *best-effort* basis; mutating a source mid-traversal can cause undefined behavior.

## Takeaways

- **SIZED**: initial Spliterator size is **exact** under API conditions, not an approximation.
- **SUBSIZED**: `trySplit()` branches remain **SIZED and SUBSIZED**; `SUBSIZED` implies `SIZED`, not the reverse.
- **IMMUTABLE**: **the traversal source** cannot suffer structural interference; does not guarantee deep immutability of elements or Spliterator thread safety.
- **CONCURRENT**: **the source** supports concurrent structural modifications with an observation policy; does not promise a snapshot or fixed size.
- Do not attach flags arbitrarily, do not rely on assumed performance, and always test key contracts when building custom Spliterators.

### Official documentation currently applicable

- [Oracle Java SE 27 — Spliterator: characteristics, trySplit, estimateSize](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Spliterator.html)
- [Oracle Java SE 27 — Spliterators utilities](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Spliterators.html)
- [Oracle Java SE 27 — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html)
- [Oracle Java SE 27 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Oracle Java SE 27 — Stream and count optimization](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
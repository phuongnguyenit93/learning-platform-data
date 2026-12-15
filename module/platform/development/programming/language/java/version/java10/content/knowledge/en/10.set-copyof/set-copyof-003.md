# Java 10 – Set.copyOf: Choosing a Representative When the Source Has Duplicate Elements

> **Topic:** Java 10 → `Set.copyOf` → **Choosing a representative when the source has duplicate elements**. This lesson uses only contracts and techniques that remain applicable in Java 17+ and modern JDKs. `Set.copyOf(Collection)` was added in Java 10; `Set.of` appeared in Java 9. The complete example is compiled with `javac --release 17`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain accurately how `Set.copyOf(source)` behaves when `source` contains multiple objects considered equal.
2. Distinguish **duplicates by `equals`** from **duplicate records by business key**.
3. Understand why `Set.copyOf` retains **an arbitrary representative element**, without guaranteeing the first or last occurrence.
4. Compare duplicate handling across `List.of`, `Set.of`, `Set.copyOf`, `HashSet`, and `LinkedHashSet`.
5. Choose a representative deterministically as required: **first wins**, **last wins**, or **by version/priority**.
6. Use `equals` and `hashCode` consistently, keep comparison key data stable, and avoid mutating objects already in a Set.
7. Understand additional constraints on `null`, iteration order, unmodifiability, copy depth, thread safety, and type inference.
8. Run a complete Java program and verify results without relying on a representative choice not guaranteed by the API.

## 2. Official Contract of `Set.copyOf`

Method signature:

~~~java
static <E> Set<E> copyOf(Collection<? extends E> coll)
~~~

This is a static method on the `java.util.Set` interface since Java 10.

It returns an **unmodifiable** `Set<E>` containing the elements from the source collection. The most important contract point for this lesson is:

> If the source collection contains duplicate elements, `Set.copyOf` retains **an arbitrary element** from the duplicate group.

Understanding that promise accurately:

- Elements are considered duplicates under the `Set` equality contract, which in practice relies on properly implemented `equals` and `hashCode`.
- The result keeps only **one representative** per group of equal elements.
- **You must not infer** that the representative is always the object added to the source first, last, with the newest timestamp, or with the fullest payload.
- "An arbitrary element" does not mean Java is required to pick randomly via a random number generator. A specific implementation may produce consistent results across runs, yet that outcome **is not an API guarantee**.
- When a mutable source collection is modified **after** copying completes, the structure of the resulting `Set` does not automatically update to match the source. This does not mean element objects are deep-copied.
- The method rejects a `null` source or a source containing `null` elements with `NullPointerException`.
- Elements cannot be added, removed, or replaced via the resulting Set API. Unsupported modification operations throw `UnsupportedOperationException`.
- The **iteration order** of the resulting Set is unspecified; do not use that order to infer which representative was selected.
- If the source is already a suitable unmodifiable Set, the implementation may reuse the object rather than creating a new Set object. Do not design logic around `result != source`.

The Oracle Java SE API explicitly specifies this "arbitrary element" behavior on `Set.copyOf(Collection)`. This is an important difference from `Set.of`, which **rejects** duplicate elements passed directly to the factory.

### 2.1. Distinguishing "Distinct Element Count" from "Representative Object"

~~~java
var data = java.util.List.of("red", "red", "blue");
var unique = java.util.Set.copyOf(data);

System.out.println(unique.size()); // 2
~~~

With `String`, the two `"red"` values have equal content and carry no extra data requiring selection; we typically only care that the set has two distinct values. However, if two objects are equal by key yet carry **different metadata**, keeping only one representative becomes an important business decision.

## 3. What Does "Duplicate" Mean in Java?

### 3.1. Set Relies on the `equals` Contract, Not Visual Similarity of Data Rows

For normal objects, Java uses `equals` to determine equality according to the class contract. Each class can choose which fields participate in comparison.

~~~java
record Product(String sku, String revision) {}

var first = new Product("p1", "old");
var second = new Product("p1", "new");

System.out.println(first.equals(second)); // false
System.out.println(java.util.Set.copyOf(
        java.util.List.of(first, second)).size()); // 2
~~~

**Why is the result 2?** By default, the record compares all components above: `sku` and `revision`. Two records with the same `sku` but different `revision` **are not duplicates under `equals`**. If business rules define "duplicate as same `sku` regardless of revision", `Set.copyOf` does not infer that rule on its own.

Do not treat matching a domain field such as customer code or SKU as equivalent to `equals` if the class does not implement equality by that field.

### 3.2. Objects with Different Identity That Are Equal by Key

A custom class can compare based on `id`:

~~~java
final class Candidate {
    private final String id;
    private final String note;

    Candidate(String id, String note) {
        this.id = java.util.Objects.requireNonNull(id);
        this.note = java.util.Objects.requireNonNull(note);
    }

    String id() { return id; }
    String note() { return note; }

    @Override
    public boolean equals(Object other) {
        return other instanceof Candidate c && id.equals(c.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

With the class above:

~~~java
var old = new Candidate("p1", "old");
var fresh = new Candidate("p1", "fresh");

System.out.println(old == fresh);      // false: two separate objects
System.out.println(old.equals(fresh)); // true: same id "p1"
~~~

`Set.copyOf(List.of(old, fresh))` will contain **one** representative element for id `p1`. However, the `note` field on the retained object could be `old` or `fresh`. Therefore, **do not read `note` from an arbitrary representative to make business decisions** when a specific version must take precedence.

### 3.3. `equals` and `hashCode` Are a Paired Contract

When overriding `equals`, you must override `hashCode` correspondingly:

- If `a.equals(b)` is `true`, `a.hashCode()` and `b.hashCode()` must be equal.
- `equals` must be consistent, reflexive, symmetric, transitive, and handle `null` according to the Java contract.
- Two unequal objects **can still have the same hash code**; a hash collision does not mean they are duplicate elements.
- Use immutable values in fields participating in comparison/hashing while objects are placed in a Set/Map.

If `equals`/`hashCode` are implemented incorrectly or a key field is mutated after an object enters a hash-based Set, `contains`/lookup results can become wrong or unpredictable. Do not "fix" such a bug by calling `Set.copyOf` repeatedly.

## 4. Arbitrary Representative: What Is Guaranteed and What Is Not

Suppose the source contains:

| Position in List | `id` | `note` | `equals` Comparison by `id` |
| --- | --- | --- | --- |
| 0 | `p1` | `old` | Equal to element at position 1 |
| 1 | `p1` | `fresh` | Equal to element at position 0 |
| 2 | `p2` | `only` | Different from the two elements above |

After:

~~~java
var copied = java.util.Set.copyOf(
        java.util.List.of(old, fresh, only));
~~~

We **are guaranteed**:

- `copied.size() == 2`, assuming `equals`/`hashCode` behave as designed.
- There is exactly one representative from the `p1` id group, and one element from the `p2` id group.
- The retained element for id `p1` is equal under `equals` to both `old` and `fresh`.
- The Set's contents cannot be structurally modified via the Set API.

We are **not guaranteed**:

- That `copied` keeps `old` just because `old` came first.
- That `copied` keeps `fresh` just because `fresh` came later.
- That the representative is chosen by version, timestamp, priority, or price.
- That iterating `copied` yields `p1` before `p2`.
- That the representative choice remains the same across JDKs, environments, implementations, or internal strategies.

A valid way to test is to verify that the representative is **one of the duplicate input objects from the source**, rather than forcing one specific choice:

~~~java
var chosen = copied.stream()
        .filter(c -> c.id().equals("p1"))
        .findFirst().orElseThrow();

boolean fromInput = chosen == old || chosen == fresh;
System.out.println(fromInput); // true
~~~

Do not write tests like `assertSame(old, chosen)` or `assertEquals("fresh", chosen.note())`, because the Set API does not promise first/last selection. If the system needs such assertions, **a representative selection policy must be implemented beforehand**.

## 5. Comparing Duplicate Handling Across Common Collections

| API / Structure | When Duplicate Elements Exist Under `equals` | Preserves Order? | Allows Modifying Collection? |
| --- | --- | --- | --- |
| `List.of("A", "A")` | Keeps both elements | Yes, by input position | No |
| `Set.of("A", "A")` | Throws `IllegalArgumentException` | No result produced | No |
| `Set.copyOf(List.of("A", "A"))` | Collapses to one; arbitrary representative | Not guaranteed | No |
| `new HashSet<>(source)` | Drops duplicates when adding | Iteration order not guaranteed | Yes |
| `new LinkedHashSet<>(source)` | Keeps the first successfully added element of each duplicate group | Preserves insertion order of distinct elements | Yes |
| `new LinkedHashMap<K,V>()` + `putIfAbsent` | **First wins** by the specified key | Preserves first key insertion order | Yes |
| `new LinkedHashMap<K,V>()` + `put` | **Last wins** by the specified key | Preserves first key insertion order for map insertion-order | Yes |

Distinctions:

- `Set.of` checks for duplicates directly in its input arguments and **throws an error**; `Set.copyOf` accepts a collection with duplicates and merges equal values.
- `HashSet` and `LinkedHashSet` do not automatically produce an immutable result; if an unmodifiable result needs to be published, take a snapshot after the deduplication step.
- `LinkedHashSet` can provide a "first wins" strategy for **equality defined by `equals`** when the source is iterated in a stable order. If duplicates must be determined by a **separate key different from `equals`**, use a Map keyed by that key.
- `Set.copyOf` is not a "last wins" tool, nor does it have an overload taking a `Comparator` or merge function to define a representative policy.
- `LinkedHashMap` keeps key insertion order, even when `put` updates the value of an existing key. When finally converted to a Set via `Set.copyOf`, do not expect that iteration order to be preserved.

### 5.1. Do Not Confuse with `Set.of`

~~~java
try {
    java.util.Set.of("A", "A");
} catch (IllegalArgumentException e) {
    System.out.println("duplicate rejected"); // enters here
}

var accepted = java.util.Set.copyOf(java.util.List.of("A", "A"));
System.out.println(accepted.size()); // 1
~~~

The source of `Set.copyOf` is already a `Collection`; a List allows duplicate elements. Conversely, `Set.of` is a factory taking a list of values to create a new Set and rejects duplicate values. The two APIs cannot be swapped unconditionally.

## 6. Need **First Wins**: Choose the Representative Before Creating the Snapshot

Example requirement: "if two records share the same SKU, keep the one that appears first in an ordered list."

Use `LinkedHashMap`:

~~~java
var firstWins = new java.util.LinkedHashMap<String, Candidate>();

for (var candidate : input) {
    firstWins.putIfAbsent(candidate.id(), candidate);
}

var chosenFirst = firstWins.get("p1"); // object arriving earlier in input
var result = java.util.Set.copyOf(firstWins.values());
~~~

Explanation:

1. `candidate.id()` is the **business key**. That is the duplicate rule explicitly defined by the program.
2. `putIfAbsent` only sets the value when the key has no existing mapping; since the source is null-checked, later occurrences do not replace earlier ones.
3. `firstWins.values()` has one representative per key. If the keys properly match the uniqueness groups of `Candidate.equals`, `Set.copyOf` no longer has to pick between two objects with duplicate ids.
4. `result` is unmodifiable, though it has no guaranteed iteration order.
5. If result ordering is part of the API contract, use `List.copyOf(firstWins.values())` instead of forcing it into a Set; `List` preserves the iteration order of `LinkedHashMap` insertion-order values.

Prerequisite: "first" must have meaning. With a `List` source having a defined order, encounter order is known. With a database result missing `ORDER BY`, a `HashSet`, or an unordered stream, "first" may not be stable across runs.

**Note on `null`:** `putIfAbsent` is defined to update even when an existing mapping is `null`. If business logic allows `null` values and still treats an existing key as "already chosen", use `containsKey` with an explicit `null` policy; the example here uses non-`null` `Candidate` instances to avoid ambiguity.

## 7. Need **Last Wins**: Explicitly Overwrite the Value by Key

With the same ordered list:

~~~java
var lastWins = new java.util.LinkedHashMap<String, Candidate>();

for (var candidate : input) {
    lastWins.put(candidate.id(), candidate);
}

var chosenLast = lastWins.get("p1"); // object with id p1 at last occurrence
var result = java.util.Set.copyOf(lastWins.values());
~~~

Each `put` with an existing key **replaces the value**, establishing a last-wins policy. Because the map holds only a single value per key, `Set.copyOf(lastWins.values())` no longer has duplicate key records to resolve.

Be aware: `lastWins` is a default insertion-order `LinkedHashMap`. Even though `p1`'s value is replaced by the last entry, the position of key `p1` in map iteration order remains the position where it first appeared. If you want "last-seen" order for the output, build a dedicated ordering policy rather than assuming replacing a value moves the key to the end.

### 7.1. When Duplicates Are Defined by `equals`, `LinkedHashSet` Can Be Used

~~~java
var firstSeen = new java.util.LinkedHashSet<>(input);
var frozen = java.util.Set.copyOf(firstSeen);
~~~

With an ordered source and proper `equals`, `LinkedHashSet.add` initially keeps the first representative; adding an equal object later does not replace it. `Set.copyOf(firstSeen)` receives a source with no remaining duplicates, so the representative was already chosen beforehand. However, **the order of `frozen` is still unspecified**, so if ordering is needed, keep `List.copyOf(firstSeen)`.

Do not apply this strategy when the domain defines duplicates by a field not included in `equals`; in that case, use a Map keyed explicitly.

## 8. Need the "Best Record" – Policy Based on Version, Time, or Priority

"First"/"last" is often insufficient for production data. For example, business rules may require keeping the record with the highest revision for each SKU, regardless of input order.

An explicit policy:

~~~java
record VersionedProduct(String sku, long version, String description) {}

var winners = new java.util.LinkedHashMap<String, VersionedProduct>();
for (var item : products) {
    winners.merge(item.sku(), item, (current, incoming) -> {
        if (incoming.version() > current.version()) return incoming;
        if (incoming.version() < current.version()) return current;
        // Example: if versions are equal, pick the lexicographically smaller description.
        return incoming.description().compareTo(current.description()) < 0
                ? incoming : current;
    });
}

var chosen = java.util.List.copyOf(winners.values());
~~~

This is an **illustrative snippet placed inside a method having a `products` variable of type `Collection<VersionedProduct>` or `List<VersionedProduct>`**, not a complete standalone program.

Advantages:

- The domain key is `sku`, without forcing the record's `equals` to be defined solely by SKU.
- The rule for choosing the highest record is explicitly written and testable.
- The tie-breaker is deterministic, avoiding input-order dependence when `version` ties (if both `version` and `description` are equal, object identity differences do not matter in this example).
- The tie-breaker can be adjusted for real needs, such as preferred source, approved status, normalized timestamp, or throwing an error on conflict.

Caveats:

- For the `VersionedProduct` record, default `equals` compares **all three components**, not just `sku`. Calling `Set.copyOf(products)` will **not automatically** merge two records with different `version` values just because they share a SKU.
- If using timestamps, specify how equal timestamps, time zones/data quality, and source ordering are handled; do not infer a business policy from a Set's iterator.
- `Map.merge` is an existing API that still applies; the merge argument must be non-`null`. When concurrency or an unstable source is involved, design appropriate coordination rather than assuming a plain `LinkedHashMap` is thread-safe.

## 9. Clarify the **Duplicate Definition** Before Using `Set.copyOf`

Common scenarios:

| Problem | True "Duplicate" Definition | Suitable Tool |
| --- | --- | --- |
| List of String tags | Two Strings with the same content under `equals` | `Set.copyOf(tags)` if order does not matter |
| List of numeric codes | Two `Integer` objects equal by value | `Set.copyOf` with a null-free source |
| Product record with SKU and revision | Duplicate across all record components, or duplicate SKU? | Clarify upfront; use a Map keyed by SKU if business logic is per-SKU |
| User entities from a database | Same ID, but objects have differing fields | Use a Map keyed by ID and a newer/older data policy |
| Events with the same event key | Same key, need to keep the newest timestamp | Map + merge by timestamp and tie-breaker |
| Values where duplicates must all be kept | Every occurrence is meaningful data | Use `List`, do not convert to Set |
| List requiring deterministic order | Uniqueness + encounter order | `LinkedHashSet`/`LinkedHashMap` then `List.copyOf` |
| Wanting to reject duplicates as invalid data | Duplicates mean invalid input | Check for duplicates actively, throw an exception with a clear message |

A common design mistake is treating `Set.copyOf` as a generic `deduplicateByKey` operation. It only understands the existing `equals` of the element type. If the business key differs from `equals` or the representative selection rule matters, a separate processing step is required.

### 9.1. Do Not Alter `equals` Just to Deduplicate One Screen

A class's `equals` affects everywhere that class appears in Sets/Maps and comparisons, not just a single screen. If an application has two different policies—for example, one API treats duplicates by `sku` and another by `(sku, revision)`—it is better to keep value objects with clear equality contracts and use a Map keyed by `sku` or a composite key record depending on context, rather than continually changing `equals` semantics.

## 10. Result Immutability and Limits of the Copy

### 10.1. Unmodifiable Set Does Not Mean Deeply Immutable

~~~java
final class MutableItem {
    String id;
    MutableItem(String id) { this.id = id; }
}

var item = new MutableItem("A");
var result = java.util.Set.copyOf(java.util.List.of(item));
item.id = "B"; // the inner object may have changed
~~~

The example only shows that an unmodifiable Set **does not prevent mutating an element**. In this class, `equals`/`hashCode` still use default identity, so changing `id` does not alter the identity-based hash key. If a class overrides `equals`/`hashCode` based on a mutable `id` field, changing `id` after adding to a Set is much more dangerous: lookups can lose consistency.

How to prevent this:

- Prefer immutable elements (well-formed records, `String`, value objects with `final` fields that do not leak mutable state).
- If an element contains nested lists/arrays, perform defensive copying as needed.
- Do not modify fields participating in `equals`/`hashCode` while an object is an element of a hash-based collection.
- In multi-threaded storage/passing mechanisms, also consider safe publication and object ownership.

### 10.2. After Copying, Modifying the Source Does Not Change the **Structure** of the Resulting Set

~~~java
var input = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var snapshot = java.util.Set.copyOf(input);
input.add("C");

System.out.println(snapshot.size()); // 2
~~~

The result does not pick up element `C` added afterward. However, if the source retains a reference to a **mutable element object** and mutates that object, observing the element through `snapshot` may change. `Set.copyOf` does not clone elements.

### 10.3. Do Not Rely on Iteration Order and Identity

~~~java
var unique = java.util.Set.copyOf(java.util.List.of("A", "B"));
~~~

Do not use `unique.iterator().next()` to claim `"A"` is the first element. If ordered output is needed, produce a sorted list:

~~~java
var ordered = unique.stream().sorted().toList(); // Java 16+
System.out.println(ordered); // [A, B]
~~~

With Java 17+, `Stream.toList()` can produce an unmodifiable list; for `String` elements, the result is suitable for publishing.

Instances returned by unmodifiable factories are described as value-based; do not build identity caches or `synchronized(result)` on their references. If a monitor lock is needed, create a separate application-owned lock object.

## 11. Null, Generic Type Inference, and Input Errors

### 11.1. Null Source or Null Element

~~~java
var withNull = new java.util.ArrayList<String>();
withNull.add(null);

// java.util.Set.copyOf(withNull); // throws NullPointerException at runtime
// java.util.Set.copyOf(null);     // throws NullPointerException at runtime
~~~

If the source comes from an external system and `null` is meaningful, choose a policy upfront: filter `null`, replace with a valid domain value, or reject the input with a clear message. Do not let `null` slip into the factory accidentally and rely on an opaque exception for a business flow needing detailed validation.

### 11.2. Generic Type of `Set.copyOf`

~~~java
java.util.List<String> names = java.util.List.of("An", "Binh");
var uniqueNames = java.util.Set.copyOf(names); // Set<String>

var emptyUnknown = java.util.Set.copyOf(java.util.List.of()); // Set<Object>
var emptyTyped = java.util.Set.copyOf(
        java.util.List.<String>of()); // Set<String>
~~~

`var` (Java 10) infers from the initializer's result type. If an empty collection lacks type info for `E` in its constructor/factory and there is no target type either, `Object` may be inferred. This is **different** from choosing a representative when elements are duplicated: one is **compile-time generic type inference**, while the other is **runtime deduplication by `equals` when building the Set**.

When designing a public API boundary, use an appropriate explicit type:

~~~java
public static java.util.Set<String> uniqueLabels(
        java.util.Collection<String> source) {
    return java.util.Set.copyOf(source);
}
~~~

The caller receives a `Set<String>` contract; this function does not promise which element is the representative if the source contains distinct objects with the same equality key. For `String` values with identical content, differences in representative usually do not affect business outcomes.

### 11.3. Do Not Equate `Set.copyOf` with `new HashSet<>(source)`

`new HashSet<>(source)` creates a **mutable** Set that may accept `null` and does not guarantee iteration order; `Set.copyOf(source)` rejects `null` and returns an unmodifiable Set. Both use the Set concept of duplicate elements, yet their contracts differ. If exact representative control is needed, handle it explicitly before creating the unmodifiable result.

## 12. Concurrency: Source Modified During Copy and Mutable Elements

There is no guarantee that `Set.copyOf(source)` takes an atomic snapshot of an `ArrayList` being concurrently modified by another thread. If copying and mutating the source are unsynchronized, there is risk of a data race or inconsistent results.

For a shared mutable source, choose one of these approaches:

- Guard **both source mutations and the copy operation** with the same lock.
- Prepare the data in the processing thread and create the snapshot before sharing.
- Use a concurrent collection and an appropriate snapshot protocol; do not treat every concurrent iterator as an atomic snapshot.
- Publish the result to other threads through a mechanism with clear `happens-before` semantics (`volatile`, locks, task handoff, `Future.get`, etc.) when visibility guarantees are required.

~~~java
final class SafeSource {
    private final Object lock = new Object();
    private final java.util.List<Candidate> data = new java.util.ArrayList<>();

    void add(Candidate value) {
        synchronized (lock) {
            data.add(value);
        }
    }

    java.util.Set<Candidate> snapshot() {
        synchronized (lock) {
            return java.util.Set.copyOf(data);
        }
    }
}
~~~

This is an **illustrative snippet using the `Candidate` class already defined**, not a standalone program. The same `lock` monitor prevents an `add` from running concurrently with `snapshot` inside the class. If a caller holds an alias to `data` and modifies it outside the lock, this guarantee is broken. `Candidate` data must be immutable or further protected if readers share it across threads.

### 12.1. Cost, Data Volume, and Update Cadence

Building a Set from a collection requires iterating and deduplicating elements, taking resources proportional to the input; do not call `Set.copyOf` repeatedly in a hot loop just to "ensure a fresh representative". If continuous per-element updates are needed, maintain a mutable/concurrent structure with clear ownership and publish snapshots in batches. If you only need the count of distinct elements, an appropriate Set can be used, though "duplicate" must still match the right equality semantics.

## 13. Complete Java 17+ Example and Verified Stdout

The following program intentionally **does not print the note of the arbitrary representative** retained by `Set.copyOf`. Instead, it verifies that the representative came from the input and has the right key; it then runs **first wins** and **last wins** using `LinkedHashMap` for deterministic output.

Save the file with the exact name **`SetCopyRepresentativeDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class SetCopyRepresentativeDemo {
    static final class Candidate {
        private final String id;
        private final String variant;

        Candidate(String id, String variant) {
            this.id = Objects.requireNonNull(id);
            this.variant = Objects.requireNonNull(variant);
        }

        String id() { return id; }
        String variant() { return variant; }

        @Override
        public boolean equals(Object other) {
            return other instanceof Candidate candidate
                    && id.equals(candidate.id);
        }

        @Override
        public int hashCode() {
            return id.hashCode();
        }

        @Override
        public String toString() {
            return id + ":" + variant;
        }
    }

    public static void main(String[] args) {
        var old = new Candidate("p1", "old");
        var fresh = new Candidate("p1", "fresh");
        var only = new Candidate("p2", "only");

        var input = new ArrayList<>(List.of(old, fresh, only));
        var arbitrary = Set.copyOf(input);

        var selected = arbitrary.stream()
                .filter(candidate -> candidate.id().equals("p1"))
                .findFirst().orElseThrow();

        System.out.println("unique-count=" + arbitrary.size());
        System.out.println("selected-is-input="
                + (selected == old || selected == fresh));
        System.out.println("selected-key=" + selected.id());
        System.out.println("contains-equivalent="
                + arbitrary.contains(new Candidate("p1", "another")));

        input.add(new Candidate("p3", "later"));
        System.out.println("source-size=" + input.size());
        System.out.println("snapshot-size=" + arbitrary.size());

        try {
            arbitrary.add(new Candidate("p4", "extra"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("copy-mutation=blocked");
        }

        try {
            Set.of(old, fresh);
        } catch (IllegalArgumentException expected) {
            System.out.println("set-of-duplicates=rejected");
        }

        var withNull = new ArrayList<String>();
        withNull.add(null);
        try {
            Set.copyOf(withNull);
        } catch (NullPointerException expected) {
            System.out.println("copy-null=rejected");
        }

        var original = List.of(old, fresh, only);
        var firstWins = new LinkedHashMap<String, Candidate>();
        var lastWins = new LinkedHashMap<String, Candidate>();

        for (var candidate : original) {
            firstWins.putIfAbsent(candidate.id(), candidate);
            lastWins.put(candidate.id(), candidate);
        }

        System.out.println("first-wins=" + firstWins.get("p1").variant());
        System.out.println("last-wins=" + lastWins.get("p1").variant());
        System.out.println("first-set-size="
                + Set.copyOf(firstWins.values()).size());
        System.out.println("last-set-size="
                + Set.copyOf(lastWins.values()).size());
        System.out.println("ordered-ids=" + firstWins.keySet());
        System.out.println("ordered-variants="
                + List.copyOf(firstWins.values()).stream()
                    .map(Candidate::variant).toList());
        System.out.println("strings-deduplicated="
                + Set.copyOf(List.of("X", "X", "Y")).size());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 SetCopyRepresentativeDemo.java
java SetCopyRepresentativeDemo
~~~

**Exact stdout** of the program (compiled and run on a modern JDK):

~~~text
unique-count=2
selected-is-input=true
selected-key=p1
contains-equivalent=true
source-size=4
snapshot-size=2
copy-mutation=blocked
set-of-duplicates=rejected
copy-null=rejected
first-wins=old
last-wins=fresh
first-set-size=2
last-set-size=2
ordered-ids=[p1, p2]
ordered-variants=[old, only]
strings-deduplicated=2
~~~

### 13.1. Breakdown of Output Lines

1. `unique-count=2`: the initial input has three `Candidate` objects, but the two with id `p1` are equal under `equals`.
2. `selected-is-input=true` and `selected-key=p1`: the representative of group `p1` is one of the input elements. The program **does not assume** whether it is `old` or `fresh`.
3. `contains-equivalent=true`: a new `Candidate` with the same id `p1` is considered equal to the representative in the Set even though the variant differs; this follows from the class's `equals` definition.
4. `source-size=4` and `snapshot-size=2`: adding an element to the source after `copyOf` does not modify the structure of the created snapshot.
5. `copy-mutation=blocked`: the `Set.copyOf` result is unmodifiable.
6. `set-of-duplicates=rejected`: the `Set.of` factory throws `IllegalArgumentException` because the two `Candidate` objects are equal.
7. `copy-null=rejected`: `Set.copyOf` rejects a `null` element.
8. `first-wins=old` and `last-wins=fresh`: first/last are **chosen explicitly with a Map**, not left to chance in `copyOf`.
9. `first-set-size=2`, `last-set-size=2`: both Maps already have a single value per key, so converting to a Set no longer has id conflicts to resolve.
10. `ordered-ids=[p1, p2]` and `ordered-variants=[old, only]`: this ordering comes from `LinkedHashMap` and `List.copyOf(map.values())`, **not** from `Set.copyOf`.
11. `strings-deduplicated=2`: two equal `X` strings are collapsed into one representative by value.

### 13.2. Why Does the Example Not Print the Arbitrary Representative?

If you wrote `System.out.println(selected.variant());`, stdout could be either `old` or `fresh`; claiming either as the "canonical output" would teach a false assumption about the Java contract. When teaching and testing APIs with an **unspecified representative**, verify general invariants like group count, keys, and input membership, and use an explicit policy whenever the representative's payload value must be deterministic.

## 14. Common Mistakes and How to Fix Them

| Misconception or Code Mistake | Consequence | How to Handle |
| --- | --- | --- |
| "`Set.copyOf` always keeps the first element" | Relies on an implementation detail | Use `putIfAbsent`/`LinkedHashSet` when encounter order is clear |
| "`Set.copyOf` always keeps the last element" | Could retain the older object | Use `Map.put` by key |
| "`Set.of` and `Set.copyOf` both deduplicate" | `Set.of` **throws an exception** on duplicate inputs | Pick the right API for the validation policy |
| "Same SKU means `equals` is true" | A record may also compare revision | Define a separate business key |
| "Equal hash codes mean duplicate" | Hash collisions do not imply equality | Implement `equals`/`hashCode` properly |
| "Overriding `equals` alone is enough" | Hash-based Sets behave inconsistently | Override `hashCode` correspondingly |
| "Using `iterator().next()` to pick the best" | Set order is not guaranteed | Compare with a business comparator or Map merge |
| "`Set.copyOf` makes a deep copy" | Mutable elements can still change | Use immutable elements and defensive copying |
| "`Set.copyOf` accepts null" | Throws `NullPointerException` | Validate/filter `null` intentionally |
| "Modifying source later changes the result" | Snapshot does not auto-update structure | Create a new snapshot if needed |
| "`Set.copyOf` always allocates a new Set" | May reuse an unmodifiable Set | Do not rely on object identity |
| "`LinkedHashMap.put` moves the key to the end" | Insertion-order Map preserves first key position | If order by last occurrence is desired, sort explicitly |
| "Using `HashSet` gives stable ordering" | `HashSet` does not guarantee iteration order | Use `LinkedHashSet`/Map + List/sort |
| "Copying from a concurrently modified ArrayList is atomic" | No transactional snapshot guarantee | Synchronize writers/copiers or use a dedicated snapshot design |
| "A unit test on one JDK saw `old` kept, so that is the contract" | Test is verifying an implementation detail | Assert only what the Java API guarantees |

## 15. Self-Check Exercises with Answers

**Exercise 1.** What is `Set.copyOf(List.of("a", "a", "b")).size()`?

**Answer:** `2`. The two `"a"` String values are equal and have only one representative.

**Exercise 2.** What happens with `Set.of("a", "a")`?

**Answer:** Throws `IllegalArgumentException` when creating the Set; unlike `Set.copyOf`, which accepts a collection containing duplicates and merges them.

**Exercise 3.** Two `Candidate` instances are different objects, yet `equals` only checks the same id while metadata differs. Does `Set.copyOf` guarantee keeping the metadata of the first `Candidate`?

**Answer:** No. It retains an arbitrary representative from the equivalence group. If metadata matters, choose the representative by business rules before freezing the collection.

**Exercise 4.** Record `record Product(String id,String rev){}` has two instances with the same id but different rev. Does `Set.copyOf` drop one?

**Answer:** No; with the default `equals` generated by the record (comparing both `id` and `rev`), the two records are not equal. If duplicates are defined by `id`, use a Map keyed by `id` or an intentional custom equality type.

**Exercise 5.** Why shouldn't `Set.copyOf` be used to automatically pick the latest version?

**Answer:** The API neither knows nor guarantees rules based on timestamps or versions. An explicit comparator/merge function is required to pick the newest version and tie-breaker.

**Exercise 6.** How do you select first-wins from an ordered List?

**Answer:** Iterate the List in encounter order and insert into `LinkedHashMap<K,V>` using `putIfAbsent(key, item)`. If an unmodifiable Set is needed, create `Set.copyOf(map.values())`; if order must be preserved, use `List.copyOf(map.values())`.

**Exercise 7.** How do you select last-wins from the same List?

**Answer:** Iterate the List and call `map.put(key, item)`. The value for an existing key is replaced by the latest item; the key's position in an insertion-order `LinkedHashMap` does not automatically move to the end.

**Exercise 8.** If the input is a `HashSet`, does "first element" have a stable meaning?

**Answer:** Not in any reliable business order, because `HashSet` does not guarantee iteration order. You need an explicit sequence/order before applying first/last wins, or select via a comparator independent of iteration order.

**Exercise 9.** After `var result = Set.copyOf(source);`, does structurally modifying `source` increase the element count of `result`?

**Answer:** Not when `source` is modified after copying finishes. However, `Set.copyOf` does not deep-copy element objects.

**Exercise 10.** Why should fields used in `hashCode` be immutable while an object is an element of a Set?

**Answer:** Because mutating the field changes the hash/equality after the object has already been positioned in a hash structure by its previous value, which can make `contains` behave unreliably.

**Exercise 11.** Does `Set.copyOf` accept a List containing `null`?

**Answer:** No. It throws `NullPointerException`. Do not use `List.of(null)` to test this policy because `List.of` already rejects `null` before `Set.copyOf` is called.

**Exercise 12.** If the result needs to be both unique by key and preserve input order, should you directly return `Set.copyOf(map.values())`?

**Answer:** No, if order is part of the contract. Use `List.copyOf(linkedHashMap.values())`, or sort a list with a specific comparator.

**Exercise 13.** An implementation today keeps the last representative in `Set.copyOf`. Should you write a test `assertSame(last, chosen)`?

**Answer:** No. That is behavior not guaranteed by the API. Tests should check that the element exists by equality, the group count, and guaranteed invariants.

**Exercise 14.** Why might `Set.copyOf` be fine for deduplicating Strings, yet wrong for processing a batch of User entities from a database?

**Answer:** Strings have clear equality and duplicate values are typically indistinguishable in business meaning. Entities may carry versions, timestamps, roles, or conflicting data; a domain key and representative rule must be defined.

**Exercise 15.** With multiple threads concurrently modifying a source `ArrayList`, is `Set.copyOf(arrayList)` alone sufficient to guarantee a consistent snapshot?

**Answer:** No. You must guard mutations/copying or pick a suitable snapshot architecture; `Set.copyOf` does not lock the source.

**Exercise 16.** Is `Set.copyOf` guaranteed to return a new Set object that does not share identity with the source?

**Answer:** No. The implementation may reuse a suitable unmodifiable source Set; design around set values and contracts, not identity or synchronization on value-based objects.

## 16. Practical Implementation Checklist

Before using `Set.copyOf` to handle duplicates in production code, verify:

1. **What is the duplicate key?** Java `equals`, business id, combination of fields, or another policy?
2. **Does the representative matter?** Do equal objects carry differing metadata?
3. **What is the selection policy?** Any, first, last, max version, priority, or reject duplicates?
4. **Is the source order deterministic?** List, SQL result with `ORDER BY`, ordered stream, or an unordered source?
5. **Is the tie-breaker deterministic?** When version/timestamp tie, what is chosen?
6. **Is element equality sound?** Consistent `equals`/`hashCode`, not depending on fields mutated after entering the Set?
7. **Could there be `null`?** Are input validation and error messages in place?
8. **Does the output need structural immutability or deep immutability?** Are there mutable entities with lingering aliases?
9. **Does the output need ordering?** If yes, use List/sort/`LinkedHashMap` beforehand, do not rely on `Set.copyOf` iteration order.
10. **Are multiple threads involved?** Is an appropriate snapshot protocol and safe publication in place?
11. **Are tests verifying the actual contract?** No asserting first/last if only `Set.copyOf` is used.
12. **Is the cost appropriate?** Avoid rebuilding an entire Set continuously when data is large and updates are frequent.

## 17. Official References

1. [Java SE 17 – Set.copyOf(Collection)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): accurately describes retaining an arbitrary representative when the source has duplicates, rejecting `null`, and not reflecting subsequent source modifications.
2. [Java SE 25 – Set interface](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): Set contract, `Set.of`, `Set.copyOf`, unmodifiability, iteration order, and value-based characteristics.
3. [Java SE 17 – Object.equals and hashCode](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Object.html): equality and hash code compatibility contract.
4. [Java SE 17 – LinkedHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedHashMap.html): insertion-order, `put`, and Map behavior when replacing values.
5. [Java SE 17 – Map.putIfAbsent and Map.merge](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html): key-based representative selection and merge policy.
6. [Java SE 17 – LinkedHashSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/LinkedHashSet.html): equality deduplication while maintaining insertion order.
7. [Java SE 17 – List interface](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html): `List` allows duplicates; `List.copyOf` gives an ordered unmodifiable snapshot.
8. [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): `var` from Java 10, helpful for understanding type inference in the examples.

**Conclusion:** `Set.copyOf` guarantees **deduplicating by equality and returning a structurally unmodifiable Set**, yet **does not guarantee which representative from a duplicate group is kept**. When a representative's payload affects business logic, write an explicit selection policy by key/priority **before** creating the snapshot. If result ordering is also required, prefer `List.copyOf` after representative selection or sort the result; do not rely on `Set.copyOf` iteration order.

# Risks When Elements Mutate Data Participating in `equals` and `hashCode` in `Set.copyOf`

*Parent topic: `Set.copyOf` (Java 10+). This lesson explains why even an unmodifiable set can suffer semantic bugs when element objects mutate fields used to determine equality or compute hash codes. The rules and examples apply to modern Java; the complete program runs on JDK 17 or later.*

## 1. What You Must Understand First

**`Set.copyOf(collection)` returns a `Set` that does not support adding, removing, or replacing elements through the set API, yet it does not automatically make every object inside immutable.** It copies *element references* as a shallow copy, rather than deep-copying each object.

If an element has mutable state used in `equals(Object)` or `hashCode()`, and that state changes while the element remains in the set, operations such as `contains`, set comparisons, or duplicate-free guarantees can yield confusing results. **The `Set` contract leaves behavior undefined if an element's state is mutated in a way that affects `equals` comparisons while the element is in the set.** Hash-based structures also depend on stable `hashCode` values to locate elements properly.

Conceptual example:

```java
var key = new MutableKey("A");
var keys = java.util.Set.copyOf(java.util.List.of(key));

// Cannot call keys.add(...) or keys.remove(...).
// Yet if another place still holds key:
key.rename("B"); // Can make lookup/uniqueness results unreliable.
```

`MutableKey` here is an illustrative class with a mutable `code` field used in `equals` and `hashCode`; the complete program appears in section 5. Being unable to modify `keys` **does not prevent** calling `key.rename(...)` through a previously retained reference.

After this lesson, you will know how to:

1. Distinguish **Set unmodifiability** from **element object immutability**.
2. Understand the relationship between `equals`, `hashCode`, and Set uniqueness.
3. Recognize bugs when a key mutates after being added/copied into a Set.
4. Design keys based on stable fields, or create immutable snapshots before placing them into a Set.
5. Handle records containing mutable collections, duplicates under `equals`, mutable sources, and concurrent access.
6. Test behavior without relying on iteration order or internal details of a specific JDK implementation.

## 2. What Does `Set.copyOf` Guarantee?

Generic API signature:

```java
public static <E> Set<E> copyOf(Collection<? extends E> coll)
```

This is a signature for reading, not a standalone Java program. `E` is the result's element type; `Collection<? extends E>` allows a source providing elements of type `E` or a subtype. The method appeared in **Java 10** and remains used in modern Java.

Key guarantees:

- The result is an **unmodifiable Set**. Mutating operations like `add`, `remove`, `clear` throw `UnsupportedOperationException`.
- The result **contains no `null`**. Passing a `null` source or a collection with `null` elements results in `NullPointerException`.
- If the source `Collection` has duplicates under `equals` at copy time, the resulting Set retains only one element per duplicate group; **no specific representative is guaranteed** to be kept.
- **There is no deterministic iteration order under the `Set.copyOf` contract.** Even if the source is ordered, do not rely on a fixed order of the resulting Set.
- Element object references may still be shared. The API does not promise to clone each `E`.
- If the input is already a suitable unmodifiable Set, the implementation may reuse the object; do not rely on `==` or result identity.

**`Unmodifiable Set` does not mean `Set<ImmutableElement>`.** The API forbids operations on the set structure, yet cannot stop a caller from mutating a mutable object the caller still references.

### 2.1. Table of Modification Types

| Operation | Does `Set.copyOf` Prevent It? | Explanation |
| --- | --- | --- |
| `result.add(x)` | Yes | Throws `UnsupportedOperationException` |
| `result.remove(x)` | Yes | Throws `UnsupportedOperationException` |
| `result.clear()` | Yes | Throws `UnsupportedOperationException` |
| Adding/removing elements in the source collection after copying | Result does not auto-update | Holds a snapshot of element references taken at creation |
| `existingElement.setCode("B")` via an external reference | No | The same element object may already be inside the Set |
| `existingElement.mutableChild.add(x)` | No | Deep contents of elements are not frozen |
| Changing a field that does **not** affect `equals`/`hashCode` | No | May be acceptable for membership semantics, though observed value changes |
| Changing a field that **does** affect `equals`/`hashCode` | No, and poses severe risk | Violates the Set stability assumption while the element is in the set |

The table does not imply every `Set.copyOf` implementation uses the exact same hash table layout. The API contract only specifies observable behavior under proper use; **buckets, tables, or lookup algorithms are not Java guarantees**.

## 3. `equals`, `hashCode`, and What "Two Duplicate Elements" Means

### 3.1. `equals` Defines Equality by Value or Business Identity

`Set` implementations generally define duplicate elements using the `equals` relation. If two objects `a` and `b` are equal, a Set must not hold both as two distinct elements under the Set contract while element state is stable.

```java
record TagKey(String code) {}

var a = new TagKey("A");
var b = new TagKey("A");

System.out.println(a.equals(b)); // true
```

The `record` in the example has an immutable `String` component, so its auto-generated `equals`/`hashCode` remain stable as long as the object keeps its designed structure. The record declaration above is an illustrative snippet that can sit at class level; to run standalone, place it in an appropriate class/file.

When a class defines `equals` itself, ensure a sound equivalence relation: reflexive, symmetric, transitive, consistent while comparison data has not changed, and `x.equals(null)` always `false`.

### 3.2. `hashCode` Must Be Consistent with `equals`

Fundamental rules:

- If `a.equals(b)` is `true`, `a.hashCode() == b.hashCode()` must hold.
- Equal hash codes do **not** mean two objects must be `equals`: hash collisions are valid.
- For hash-based lookup structures, an element's hash code and equality relation must remain stable **for as long as the element is a member**.

Example:

```java
@Override
public boolean equals(Object other) {
    return other instanceof MutableKey key
            && java.util.Objects.equals(code, key.code);
}

@Override
public int hashCode() {
    return java.util.Objects.hashCode(code);
}
```

If `code` changes from `"A"` to `"B"`, `hashCode()` changes too; the object can become equal to another element already in the Set. Even though `rename` itself is valid under the class's rules, using this object as an **element of an active Set** breaks semantic assumptions.

### 3.3. Not Every Mutable Field Is Equally Dangerous

An object can contain:

- A fixed `id`, used in `equals`/`hashCode`.
- A modifiable `displayLabel`, **not** participating in `equals`/`hashCode`.

In that case, changing `displayLabel` neither makes the object equal to another object nor alters its hash code. This is often an acceptable design for sets keyed by **stable identity**. Still, the Set is not deeply immutable: other consumers can observe the new display name through the element object.

**Avoid this design bug:** implementing `equals` using only `id` while computing `hashCode` from both `id` and `displayLabel` violates the contract if two objects share `id` with different labels: they are equal yet can have different hashes. The fields used by `hashCode` must align with the equality logic.

## 4. What Happens When a Key Mutates Inside a Set?

Suppose at set creation time there are three elements:

```text
A    B    C
(3 distinct keys under equals and hashCode)
```

Later, somewhere else mutates object `A` to code `B`:

```text
B    B    C
(3 references still exist, yet now two elements are equal)
```

The set does not detect this and re-run deduplication. Consequently:

- `size()` can still report the element count from the old structure, even though current values now collide under `equals`.
- Searching with `contains` using a new object equal to the mutated element can produce unexpected results; do not write code depending on it.
- If an implementation relies on slots/hash tables computed at creation, the new hash may not match the old slot, causing the element not to be found even though iteration still visits it.
- Comparisons between two Sets or logic assuming distinct keys can become unreliable.
- `Set.copyOf` forbids editing the set via `remove`/`add`; you cannot "fix it in place" by removing and re-adding on the result itself.

Important: **do not assert specifically that `contains` always returns `false` or `true` on every JDK after mutation**. When an element's equality state changes inside a Set, the Set contract leaves behavior undefined. The goal of this lesson is to **prevent that situation**, not memorize an outcome tied to internal layout.

## 5. Java 17+ Program: An Unmodifiable Set Can Still Hold Two Equal Keys After Mutation

Create the file **`MutableEqualityDemo.java`**:

```java
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class MutableEqualityDemo {
    static final class MutableKey {
        private String code;

        MutableKey(String code) {
            this.code = code;
        }

        String code() {
            return code;
        }

        void rename(String next) {
            code = next;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof MutableKey key
                    && Objects.equals(code, key.code);
        }

        @Override
        public int hashCode() {
            return Objects.hashCode(code);
        }
    }

    public static void main(String[] args) {
        var first = new MutableKey("A");
        var second = new MutableKey("B");
        var third = new MutableKey("C");

        var frozenSet = Set.copyOf(List.of(first, second, third));
        var originalHash = first.hashCode();

        System.out.println("before=" + frozenSet.stream()
                .map(MutableKey::code).sorted().toList());
        System.out.println("sizeBefore=" + frozenSet.size());

        first.rename("B");

        System.out.println("after=" + frozenSet.stream()
                .map(MutableKey::code).sorted().toList());
        System.out.println("sizeAfter=" + frozenSet.size());
        System.out.println("nowEqual=" + first.equals(second));
        System.out.println("hashChanged="
                + (first.hashCode() != originalHash));
        System.out.println("sameReference=" + frozenSet.stream()
                .anyMatch(item -> item == first));

        try {
            frozenSet.add(new MutableKey("D"));
        } catch (UnsupportedOperationException ex) {
            System.out.println("addBlocked=true");
        }
    }
}
```

Run:

```bash
javac --release 17 MutableEqualityDemo.java
java MutableEqualityDemo
```

Stdout (intentionally `sorted()` so it does not depend on Set iteration order):

```text
before=[A, B, C]
sizeBefore=3
after=[B, B, C]
sizeAfter=3
nowEqual=true
hashChanged=true
sameReference=true
addBlocked=true
```

Analysis:

1. Before the change, `first`, `second`, and `third` are distinct by `code`; `Set.copyOf` accepts three elements.
2. `frozenSet` blocks adding `D`, yet the caller still holds the `first` reference.
3. Calling `first.rename("B")` mutates a field used by both `equals` and `hashCode`.
4. `first.equals(second)` becomes `true`. The Set's iterator still visits the three stored references, so listing codes after sorting gives `[B, B, C]`.
5. `sizeAfter` does not auto-update for the new equality relation; `addBlocked` confirms the set remains unmodifiable via its API.
6. `sameReference=true` shows `Set.copyOf` did not clone `first`.

The example **does not call `contains` to assert a fixed true/false value**, because the goal is to demonstrate the risk under the Java contract without relying on how a JDK implements its hash table.

### 5.1. This Is an Element Object Issue, Not a `var` Issue

You could declare:

```java
Set<MutableKey> frozenSet =
        Set.copyOf(List.of(first, second, third));
```

instead of `var frozenSet = ...`. The risk is completely unchanged: the compile-time type is still a Set of `MutableKey`, and object state can still mutate through another reference.

Similarly, `final var frozenSet = ...` only prevents **reassigning the variable** `frozenSet`. It does not make elements inside immutable; `final` is not a deep-copy mechanism.

## 6. Better Design: A Stable Identifier Participating in `equals`/`hashCode`

If an object genuinely needs mutable attributes such as a display label, identify a **stable identity key** for comparison. For example:

- `id` is assigned once and never changes.
- `displayLabel` is updated yet excluded from `equals`/`hashCode`.

Create **`StableIdentityDemo.java`**:

```java
import java.util.List;
import java.util.Set;

public class StableIdentityDemo {
    static final class Item {
        private final String id;
        private String note;

        Item(String id, String note) {
            this.id = id;
            this.note = note;
        }

        String note() {
            return note;
        }

        void updateNote(String next) {
            note = next;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Item item
                    && id.equals(item.id);
        }

        @Override
        public int hashCode() {
            return id.hashCode();
        }
    }

    public static void main(String[] args) {
        var item = new Item("K1", "draft");
        var items = Set.copyOf(List.of(item));
        var hashBefore = item.hashCode();

        item.updateNote("published");

        System.out.println("hashStable="
                + (item.hashCode() == hashBefore));
        System.out.println("lookupByStableId="
                + items.contains(new Item("K1", "another")));
        System.out.println("updatedNote="
                + items.iterator().next().note());
    }
}
```

Run:

```bash
javac --release 17 StableIdentityDemo.java
java StableIdentityDemo
```

Stdout:

```text
hashStable=true
lookupByStableId=true
updatedNote=published
```

Meaning:

- `id` is `final` and used consistently in `equals`/`hashCode`.
- Changing `note` does not alter the object's identity.
- The Set can look up by a new `Item` object with the same `id` in this valid scenario.
- `updatedNote=published` also proves **the element object remains mutable** and the state visible via the Set has changed.

Conditional caveat: `id` must truly be **stable, non-null by contract, and unique within the relevant business scope**. A `final String id` field is only safe if code does not allow invalid values in; with a mutable reference object placed in a `final` field, `final` itself does not protect deep contents.

If business rules define two objects as equal based on **their entire state**, you cannot arbitrarily drop mutable fields from `equals` just to make a Set work. In that case, switch to immutable snapshots or a different lifecycle-management structure.

## 7. Records Are Shallowly Immutable; Mutable Components Still Need Attention

Java `record`s automatically provide `equals`/`hashCode` based on their components. A record does not permit reassigning component fields normally, yet **a `final` reference to a mutable collection does not make that collection immutable**.

The following example creates a record containing a `List<String>`. `List.hashCode()` and `List.equals()` depend on the list's elements; mutating the list externally can cause the record's hash code to change.

Create **`RecordMutationDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class RecordMutationDemo {
    record Team(List<String> names) {}

    record SafeTeam(List<String> names) {
        public SafeTeam {
            names = List.copyOf(names);
        }
    }

    public static void main(String[] args) {
        var mutableNames = new ArrayList<>(List.of("An"));
        var team = new Team(mutableNames);
        var teams = Set.copyOf(List.of(team));
        var hashBefore = team.hashCode();

        mutableNames.add("Binh");

        System.out.println("recordHashChanged="
                + (hashBefore != team.hashCode()));
        System.out.println("recordNames="
                + teams.iterator().next().names());

        var external = new ArrayList<>(List.of("An"));
        var safeTeam = new SafeTeam(external);
        var safeTeams = Set.copyOf(List.of(safeTeam));
        var safeHashBefore = safeTeam.hashCode();

        external.add("Binh");

        System.out.println("safeHashStable="
                + (safeHashBefore == safeTeam.hashCode()));
        System.out.println("safeNames="
                + safeTeams.iterator().next().names());
    }
}
```

Run:

```bash
javac --release 17 RecordMutationDemo.java
java RecordMutationDemo
```

Stdout:

```text
recordHashChanged=true
recordNames=[An, Binh]
safeHashStable=true
safeNames=[An]
```

Analysis:

- `Team` keeps the `mutableNames` reference directly. Changes to the `List` cause the record's `hashCode` to change along with it.
- `Set.copyOf(List.of(team))` **does not** deep-copy the record or the list inside the record.
- In `SafeTeam`, the compact constructor replaces the input list with `List.copyOf(names)`, preventing external code from adding/removing elements through `external` to alter the record's component.
- The result is safe in the example because the list elements are `String`, which is immutable. If a component is `List<MutableUser>` where `MutableUser.equals`/`hashCode` depend on mutable properties, `List.copyOf` still **does not** solve deep immutability.

**Do not assume "record" means deeply immutable by default.** What must stay stable is all data used by equality and hashing, including nested objects and collections.

## 8. Good Design: Store Immutable Key Values in the Set

When you only need to query a set of codes, statuses, or keys, you can transform mutable input data into an **immutable key value** before calling `Set.copyOf`:

```java
// Illustrative snippet inside an appropriate class/method.
record UserKey(String id) {}

var sourceUserIds = java.util.List.of("U1", "U2");
var keys = java.util.Set.copyOf(
        sourceUserIds.stream()
                .map(UserKey::new)
                .toList()
);
```

This snippet uses `UserKey` holding an immutable `String`; as long as business IDs are kept stable, Set values do not depend on a mutable `User` object outside the set. `Set.copyOf` accepts `List<UserKey>`, and `Set<UserKey>` is the result. Set order is not guaranteed; if an ordered list must be output, sort for presentation.

For objects with multiple fields determining `equals`, you can build an immutable **snapshot/key object** containing only those fields according to the business contract. Avoid placing complex mutable beans directly into a Set when you cannot control where keys might be modified.

### 8.1. Validate Before Freezing

A trustworthy key also needs valid input data:

```java
record UserKey(String id) {
    public UserKey {
        java.util.Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
    }
}
```

This is an **alternative definition** of `UserKey` for scenarios needing validation; do not combine it with the earlier record of the same name in the same scope. It ensures the ID is non-`null` and non-blank; other identifier rules depend on real needs. `Set.copyOf` rejects `null` elements, yet does not validate internal `id` fields inside each object.

### 8.2. If Objects Need Modification, Manage Lifecycle Intentionally

There are two common approaches:

1. **Mutating objects outside the Set:** create immutable keys or snapshots, then build the Set from those snapshots. Mutating the original object's state does not alter the stored key values.
2. **Changing membership after each update:** build a **new** Set from the normalized/snapshot values and swap the Set reference held by the owner. Do not attempt `add`/`remove` on the Set returned by `Set.copyOf`.

If using a mutable `HashSet`, a disciplined workflow is to **remove the element under its old key before changing hash-related info**, then re-add it under the new key. However, this is a disciplined mutable-collection practice and **does not apply directly** to `Set.copyOf` because it is unmodifiable. Also, do not wait until after mutation to call `remove` assuming the old element will be found: the hash table may no longer locate the slot.

## 9. Duplicate Elements When Copying and When Mutating After Copying

### 9.1. Duplicates Present in the Source

Suppose two distinct objects are considered equal by `equals`:

```java
// Suppose MutableKey.equals/hashCode rely only on code:
var a = new MutableKey("K");
var b = new MutableKey("K");
var copied = java.util.Set.copyOf(java.util.List.of(a, b));

System.out.println(copied.size()); // 1
```

`Set.copyOf` retains one representative from the duplicate group, **without promising `a` or `b`**. If they carry other attributes not in `equals` (such as labels or creation time), do not pick `Set.copyOf` as the mechanism deciding "which record to keep".

If business logic must prefer the newest or higher-quality record, **specify the deduplication logic beforehand** (for instance, a Map by ID with an explicit conflict-resolution function), and then copy the desired values.

### 9.2. Duplicates Arising After the Set Is Created

This differs from `Set.copyOf` receiving a source with duplicates. `Set.copyOf` ensures duplicate handling **at the moment it inspects source elements**. It does not monitor or re-deduplicate when objects inside are mutated afterward.

As in section 5's program, two elements initially having codes `A` and `B` end up both having code `B`; the set can still report three entries and no longer satisfy the expectation of "holding distinct values". Do not infer that because the set is unmodifiable, equality among its elements is frozen too.

### 9.3. Avoid Relying on Order and Identity

`Set.copyOf` does not guarantee iteration order. Therefore, in examples that verify lists of codes, use:

```java
var sortedCodes = copied.stream()
        .map(MutableKey::code)
        .sorted()
        .toList();
```

That produces ordered output from data at iteration time, not proof that the Set itself is ordered. When mutable objects are altered concurrently during iteration or sorting across threads, synchronization is still required.

Do not use `==` to compare Sets returned by `copyOf`. Only use `==` intentionally in examples to demonstrate that **element references** point to the exact same object, not as a business definition of equality.

## 10. How Do `Set.copyOf`, `Collections.unmodifiableSet`, and `HashSet` Differ?

| API / Structure | Allows Modifying the Set Itself? | Depends on Source Collection After Creation? | Freezes Element Objects? |
| --- | --- | --- | --- |
| `Set.copyOf(collection)` | No | Does not directly reflect source adds/removes; may keep same element objects | No |
| `Collections.unmodifiableSet(set)` | Not through the view | Is a **view**, typically reflects changes to the backing set | No |
| `new HashSet<>(collection)` | Yes | Structure independent of source after copying | No |
| `Set.of(elements...)` | No | Takes elements directly, no source `Collection` | No |

None of these options automatically makes a mutable element safe as a key if state participating in `equals`/`hashCode` changes.

`HashSet` permits modifying the set itself, yet it also relies on `equals`/`hashCode`. If you mutate an element's hash key while it sits in a `HashSet`, calling `contains`/`remove` can fail similarly. **Replacing `Set.copyOf` with `HashSet` does not fix a mutable-key design flaw.**

`Collections.unmodifiableSet(set)` is not a deep-freeze mechanism either. It only blocks edits through the view; another reference can still modify the backing set or element objects.

If the goal is a set structurally independent of the source that forbids adding/removing, `Set.copyOf` is suitable. If the goal is business-immutable elements, solve it at the **element type and comparison data level**.

## 11. What to Check When Suspecting a Bug?

Common symptoms:

- An element is visible during iteration, yet `contains` after a key update gives unexpected results.
- `size()` does not match the count of distinct codes/values observed after data changes.
- Two objects share the same code after an update operation, even though they differed when the Set was built.
- Comparisons between two Sets vary with internal object state.
- Code assumes `Set.copyOf` protected the data, yet fields or child collections of elements continue to be mutated.

Debugging procedure:

1. Identify the **actual element type** and its `equals`/`hashCode` implementations; check nested fields they invoke too.
2. Determine whether objects are mutated **after being placed in the Set**; especially via aliases from the source collection, caches, another service, or getters returning mutable objects.
3. Log fields participating in comparison and hash codes **before/after** mutation in a suitable test environment.
4. Compare `equals` across elements and check whether two elements newly became equal.
5. Iterate the Set to inspect existing references; avoid asserting a specific `contains` outcome in a contract-violated state.
6. Build a minimal runnable reproduction, such as section 5's code, with sorted output to eliminate iteration-order noise.
7. Redesign keys/snapshots and re-run tests with a stable structure, instead of relying on whichever JVM "happens to work".

**Logging caution:** do not print sensitive customer identifiers into production logs just to debug. In illustrative lessons, dummy values like `A`/`B`/`C` are enough to prove the mechanism.

### 11.1. Testing True Business Invariants

Useful tests include:

- Distinct objects sharing the same **stable ID** must satisfy `equals` and have the same `hashCode`.
- Changing a display field **outside identity** must not alter `equals`/`hashCode`.
- If designing immutable snapshots, modifying the source collection/objects after creation must not alter the snapshot's identity fields.
- `Set.copyOf` rejects `null` and forbids `add`/`remove`; that is a separate API contract.
- Do not write tests expecting a specific `Set.copyOf` iteration order.
- Do not write tests expecting `contains` to always return `false` after a contract-breaking mutation; what should be tested is that the code **prevents such mutation from occurring** on active keys.

## 12. Concurrent Access Makes the Risk Harder to Detect

If multiple threads concurrently read a Set and mutate element objects, users can encounter hard-to-reproduce states: one thread computes a hash while another mutates a field used in `equals`, or iteration sees one point in time while a lookup observes a different state.

`Set.copyOf` does not manage synchronization of element objects. It does not make:

- Element state immutable.
- Element property mutations atomic.
- Observed values across multiple fields consistent.
- Multi-threaded processing automatically thread-safe.

For shared data, prefer **immutable keys/values**, proper safe publication, and suitable synchronization for any remaining mutable parts. When taking snapshots from a source collection being mutated concurrently, manage how the source is read to ensure data consistency per application needs. Calling `Set.copyOf` alone does not replace concurrency design.

## 13. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "`Set.copyOf` is immutable, so elements cannot change." | Only the Set is unmodifiable; elements can still be shared references to mutable objects |
| "`final var result = Set.copyOf(...)` solves it." | `final` prevents reassigning the variable, not mutating element objects |
| "Changing a hash field guarantees `contains` returns `false`." | Behavior is undefined per contract; do not rely on a fixed outcome |
| "If `Set.copyOf` is created from a List, order always matches the List." | There is no guarantee on iteration order of the resulting Set |
| "Even if elements change, the Set will re-deduplicate itself." | There is no mechanism re-evaluating object equality after copying |
| "Records are always deeply immutable." | Records can hold mutable collections or objects in components |
| "`List.copyOf` inside a record handles all nested mutable objects." | Only protects the List structure; nested mutable elements can still affect `equals`/hash |
| "`HashSet` is mutable, so changing an element's hash while in the set is fine." | `HashSet` also requires stable keys during membership |
| "Only fixing `hashCode` is enough, no need to check `equals`." | Both methods must be consistent; equal objects must share the same hash code |
| "Copying the source creates a deep copy of every element." | `Set.copyOf` does not clone element objects |
| "If duplicates exist, the Set always keeps the first record." | `Set.copyOf` picks an unspecified representative among duplicates |
| "`Set.copyOf` is thread-safe for all element objects." | No synchronization guarantee for internal mutable state |

## 14. Exercises with Answers

### Exercise 1 — Identify the Issue

A `Product` class uses `sku` and `price` in `equals`/`hashCode`. Create:

```java
var products = Set.copyOf(sourceProducts);
```

Later, another place updates the `price` of a `Product` sitting in the set. What is dangerous?

**Answer:** Because `price` is part of the equality and hash definition, updating it can alter the hash and equality relation while the element is in the Set. The Set contract leaves behavior undefined when `equals` changes that way. If product identity is a stable `sku` in business rules, consider relying solely on `sku`; if price is part of the comparable value, use an immutable snapshot carrying that price.

### Exercise 2 — Distinguish Unmodifiable and Immutable

Given:

```java
var builder = new StringBuilder("A");
var set = Set.copyOf(List.of(builder));
builder.append("B");
```

Why can `set.iterator().next().toString()` yield `"AB"`?

**Answer:** The Set holds the same `StringBuilder` without cloning it. `StringBuilder` uses identity-based `Object.equals`/`hashCode` because it does not override them, so mutating its content does not change those two methods by content; yet the value observed through the Set still changes. This illustrates *shallow* copying, distinct from keys using mutable content in `equals`/`hashCode`.

### Exercise 3 — Why Does `size` Not Reflect the New Key?

A Set is created from objects with codes `A`, `B`, `C`. Later `A`'s code is changed to `B`, and `equals` relies on code. Why does the size not necessarily drop to 2?

**Answer:** The Set does not re-scan elements to deduplicate after mutation. The new state violates the equality stability assumption. The structural size can remain 3, as shown in section 5's program.

### Exercise 4 — Record with a Mutable List

```java
record Group(List<String> names) {}
var names = new ArrayList<>(List.of("An"));
var group = new Group(names);
var set = Set.copyOf(List.of(group));
names.add("Binh");
```

If the record uses auto-generated `equals`/`hashCode`, what is the risk?

**Answer:** The record compares the `names` component; `List`'s `equals`/`hashCode` depend on its elements. After `names.add`, `group`'s hash and equality relation can change. Use a defensive copy `names = List.copyOf(names)` in the constructor alongside immutable elements to keep values stable.

### Exercise 5 — Field Not Used for Identity

An `Item` object has a `final String id` and a mutable `String note`; `equals`/`hashCode` depend solely on `id`. After placing it in a Set, does updating `note` break membership?

**Answer:** As long as `id` is stable and `equals`/hash implementations depend solely on `id`, changing `note` does not alter equality or hash; lookups by `id` remain valid. However, the Set is not deeply immutable: readers can see the updated `note`, and synchronization is needed if read/written across threads.

### Exercise 6 — Duplicates in the Source

Two objects share `code = "X"`, with `equals`/`hashCode` based on `code`, yet each object has a different label. Which label will `Set.copyOf(List.of(a,b))` retain?

**Answer:** No specific representative is guaranteed. Do not rely on source order to select which object is kept. To choose by business criteria, resolve duplicates before calling `Set.copyOf`.

### Exercise 7 — Handling When an ID Needs to Change

You want to change the ID of an object currently used as a key element in a `Set.copyOf`. What is the valid approach?

**Answer:** Keep the old key object immutable, create a new key value, and **build a new resulting Set** from the updated normalized data. Do not mutate the ID field inside an object already in the Set, and do not try to call `remove` on the `Set.copyOf` result. The set owner decides when to switch references to the new snapshot.

## 15. Application Checklist

Before putting objects into `Set.copyOf`:

1. **Which fields does `equals` use?** Can they change after the object enters the Set?
2. **Is `hashCode` consistent with `equals`?** Equal objects must have the same hash.
3. **Does the object hold references to mutable collections/arrays/objects?** `record` and `final` only guard references, not automatically their contents.
4. **Do any aliases outside the Set still hold the object for mutation?** Source collections, repositories, caches, or callers may retain references.
5. **Do values participating in identity need a snapshot?** If so, create an immutable key, validate it, and copy nested data appropriately.
6. **Can the source contain `null` or duplicates?** `Set.copyOf` rejects `null` and retains an arbitrary representative of duplicate groups.
7. **Is anything depending on iteration order?** If yes, pick a different structure/model or sort on output.
8. **Are other threads mutating elements or the source during copying?** Design explicit access coordination.
9. **Do tests verify invariants before/after valid update operations?** Avoid tests relying on undefined behavior after mutation.
10. **Is storing the entire object in the Set really necessary?** Sometimes storing an immutable ID/value object is simpler and safer.

**Takeaway:** `Set.copyOf` creates an **unmodifiable Set** and preserves *element references*, without freezing their contents. If state participating in `equals`/`hashCode` changes while an element is in the set, lookup/uniqueness guarantees are no longer reliable under the Java contract. The stable design is to use **immutable keys**, keep identity fields fixed, or build defensive snapshots before putting elements into a Set; when key data must change, construct a new Set from the new values.

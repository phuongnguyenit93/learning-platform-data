# Java 10 — Set.copyOf: Restrictions on Adding, Removing, and Modifying via Iterator

## Objectives

`Set.copyOf(Collection<? extends E>)` was introduced in **Java 10**. It creates a `Set` whose **membership cannot be modified** from a collection. This lesson focuses on how to read and iterate over the result without mistaking `Iterator` for a mechanism to modify its contents.

After this lesson, you will be able to:
1. Distinguish read operations such as `contains`, `size`, and `iterator.hasNext/next` from operations that mutate the set.
2. Explain why `add`, `remove`, `clear`, `removeIf`, and `iterator.remove()` are all blocked on `Set.copyOf`.
3. Know that a standard `Iterator<E>` **does not have** `add` or `set`; this is a difference from `ListIterator`.
4. Distinguish **unable to change set membership** from **unable to change element objects**.
5. Perform updates by creating a new mutable set and then using `Set.copyOf` to publish an unmodifiable set.
6. Write tests without relying on iteration order or the identity of the set object.

All rules presented apply to modern Java. Standalone runnable examples target **Java 17+**, and the core behavior of `Set.copyOf` also applies to Java 10. No deprecated APIs are used.

## 1. Official Contract of Set.copyOf

API signature (declaration excerpt for recognition, not code to write yourself):

```java
static <E> Set<E> copyOf(Collection<? extends E> coll)
```

Example inside a method:

```java
Set<String> permissions = Set.copyOf(List.of("READ", "WRITE"));
```

Requires importing `java.util.Set` and `java.util.List`. The resulting Set has two elements `READ`, `WRITE`. You can query `permissions.contains("READ")` or iterate over them, yet **cannot add or remove** elements through the set's API.

Key points to grasp:

- The resulting Set is **unmodifiable**: any mutator method on a Set created by `Set.copyOf` throws `UnsupportedOperationException`.
- Reading, querying, and iteration operations remain supported.
- The source collection can be a `List` or `Set`. `copyOf` retains only **one element per equivalence group**, because the result is a set.
- If the source has multiple objects equal under `equals`, **which representative is kept is not guaranteed**.
- `null` is not accepted in either the source collection or elements; violating this results in `NullPointerException`.
- Structural modifications to the source collection after copying **do not affect** the resulting set.
- Elements are not deep-copied: references to mutable objects may still be held.
- The iteration order of the resulting set is **unspecified**; do not rely on insertion order from the source.
- An input that is already a suitable unmodifiable set may be reused; do not rely on `==` or implementation class names.

**Version difference:** `Set.of("A", "B")` appeared in **Java 9**; `Set.copyOf(Collection)` appeared in **Java 10**. `Set.of("A", "A")` throws `IllegalArgumentException` for duplicate arguments, whereas `Set.copyOf(List.of("A", "A"))` is valid and has one `"A"` element.

## 2. Iterator on Set.copyOf: Readable, Not Removable

Calling `set.iterator()` returns an `Iterator<E>`. This interface supports:
- `hasNext()`: checks whether any elements remain.
- `next()`: retrieves the next element. If exhausted, `next()` throws `NoSuchElementException`.
- `forEachRemaining(Consumer)`: processes each remaining element in turn.
- `remove()`: an **optional** operation to remove the element most recently returned by `next()` from the collection the iterator traverses. On a set from `Set.copyOf`, this operation is **unsupported**.

Readable example:

```java
var roles = Set.copyOf(List.of("ADMIN", "EDITOR"));
var iterator = roles.iterator();

while (iterator.hasNext()) {
    String role = iterator.next();
    System.out.println(role);
}
```

This is a code snippet placed in a method, requiring imports for `Set` and `List`. It prints the two roles, yet **without a fixed stdout order** because the resulting set's iteration order is not guaranteed.

Runtime error example:

```java
var roles = Set.copyOf(List.of("ADMIN", "EDITOR"));
var iterator = roles.iterator();
iterator.next();   // Reading an element is valid
iterator.remove(); // UnsupportedOperationException
```

This snippet intentionally throws an exception. Calling `next()` first demonstrates that `remove()` is blocked **because the collection is unmodifiable**, not because no element had been visited yet.

A `for-each` loop also iterates via an iterator; it does not grant modification rights:

```java
for (var role : roles) {
    System.out.println(role); // Valid: read-only
}
```

**Do not try to rewrite the loop to "bypass" the restriction.** An iterator obtained from `Set.copyOf` must always be treated as a read-only iterator.

### 2.1. Iterator Does Not Have add or set

The following two calls are **compile-time errors** (commented out):

```java
var iterator = roles.iterator();
// iterator.add("VIEWER"); // Invalid: Iterator has no add(E)
// iterator.set("OWNER");  // Invalid: Iterator has no set(E)
```

`ListIterator<E>` for lists additionally provides `add` and `set` under its own contract; a `Set` has no positional index for replacing elements that way and does not return a `ListIterator`. Thus, "modifying a Set via iterator" cannot mean calling `set(...)`.

To "replace element A with B" in a mutable `Set`, you typically **remove A and then add B**. With `Set.copyOf`, perform those steps on a **new mutable set** and publish a new snapshot.

## 3. Blocked Mutator Methods

| Operation | Intent | Behavior on Set.copyOf |
|---|---|---|
| `add(value)` | Add element | `UnsupportedOperationException` |
| `addAll(collection)` | Add multiple elements | `UnsupportedOperationException` |
| `remove(value)` | Remove element | `UnsupportedOperationException` |
| `removeAll(collection)` | Remove a group | `UnsupportedOperationException` |
| `retainAll(collection)` | Keep only matching group | `UnsupportedOperationException` |
| `clear()` | Remove all | `UnsupportedOperationException` |
| `removeIf(predicate)` | Remove elements matching condition | `UnsupportedOperationException` |
| `iterator.remove()` | Remove last iterated element | `UnsupportedOperationException` |

The **Unmodifiable Sets** Javadoc for `Set.of`/`Set.copyOf` states that mutators are always rejected. Do not rely on calling a mutator that "would not actually change anything", such as `remove("not-present")`, to assume the set permits mutation.

Distinguish these exceptions:
- `UnsupportedOperationException`: an operation blocked by the implementation due to the unmodifiable contract.
- `NoSuchElementException`: the iterator has no more elements yet you still call `next()`.
- `ConcurrentModificationException`: can occur on other mutable collections when modified during iteration; it is **not** the mechanism `Set.copyOf` uses to block mutation.

### 3.1. removeIf Does Not Filter and Return a New Set

`removeIf` looks like `filter` because it accepts a predicate, yet it **mutates the collection directly**:

```java
roles.removeIf(role -> role.startsWith("A"));
```

On a set created by `Set.copyOf`, this call is blocked. To exclude elements into a **new result**, filter using a stream and collect into a new set, or create a new `HashSet` and call `removeIf` on it.

### 3.2. forEach Does Not Grant Modification Rights

This snippet still violates the contract:

```java
roles.forEach(role -> roles.remove(role));
```

`forEach` only iterates. Calling `roles.remove(...)` inside the callback still attempts to modify an unmodifiable set, so it is rejected. Moreover, modifying the same collection being iterated is also a frequent source of bugs on mutable implementations. Build a separate result if needed.

## 4. Complete Java 17+ Example: Testing Each Operation

Save the file **`SetCopyMutationDemo.java`**:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class SetCopyMutationDemo {
    static String label(Runnable action) {
        try {
            action.run();
            return "allowed";
        } catch (UnsupportedOperationException ex) {
            return "blocked";
        }
    }

    public static void main(String[] args) {
        var source = new LinkedHashSet<>(List.of("red", "blue"));
        Set<String> frozen = Set.copyOf(source);

        var iterator = frozen.iterator();
        String first = iterator.next();
        System.out.println("readItemPresent=" + frozen.contains(first));

        System.out.println("iteratorRemove=" + label(iterator::remove));
        System.out.println("add=" + label(() -> frozen.add("green")));
        System.out.println("remove=" + label(() -> frozen.remove("red")));
        System.out.println("removeIf="
                + label(() -> frozen.removeIf("blue"::equals)));
        System.out.println("clear=" + label(frozen::clear));

        System.out.println("unchanged="
                + frozen.equals(Set.of("red", "blue")));

        source.add("green");
        source.remove("red");
        System.out.println("snapshotStable="
                + frozen.equals(Set.of("red", "blue")));
        System.out.println("sourceChanged="
                + source.equals(Set.of("blue", "green")));
    }
}
```

Run on JDK 17 or later:

```bash
javac --release 17 SetCopyMutationDemo.java
java SetCopyMutationDemo
```

**Exact stdout, independent of iteration order:**

```text
readItemPresent=true
iteratorRemove=blocked
add=blocked
remove=blocked
removeIf=blocked
clear=blocked
unchanged=true
snapshotStable=true
sourceChanged=true
```

Detailed explanation:

1. `source` is a mutable `LinkedHashSet`. `frozen` is created via `Set.copyOf(source)` and is therefore unmodifiable.
2. `iterator.next()` is allowed; the program checks `frozen.contains(first)` instead of guessing whether `red` or `blue` comes first.
3. `label` takes a `Runnable` and turns the exception into the label `blocked` for demonstration. Every tested mutator is blocked.
4. `Set.equals` checks membership without depending on order, making the output predictable.
5. When `red` is removed and `green` is added to `source`, the source set changes while `frozen` still holds `red` and `blue`.

In business code, do not use a helper like `label` to swallow exceptions and pretend an update succeeded. If a set is unmodifiable, the right action is to build a different set.

## 5. "Modifying via Iterator" Has Two Different Meanings

### 5.1. Modifying Set Membership

Changing which objects belong to the set includes:
- Adding a new object: `add`;
- Removing an existing object: `remove`, `iterator.remove`;
- Replacing object A with B: logically removing A and then adding B;
- Dropping elements by condition: `removeIf`, `removeAll`, or `retainAll`.

These operations are all **set mutators** and are blocked on a `Set.copyOf` result.

### 5.2. Modifying the State of an Object Already Inside the Set

`Set.copyOf` **does not deep-copy** elements. If an object inside has a setter, calling that setter via a reference obtained from the iterator can succeed:

```java
var ticket = new Ticket(101, "draft");
var items = Set.copyOf(Set.of(ticket));

items.iterator().next().setStatus("approved");
```

This snippet assumes a `Ticket` class with an appropriate constructor and `setStatus` method. Calling `setStatus` mutates the **element object**, rather than calling a `Set` mutator. That does not mean the set's `Iterator` permits `remove`.

**Be especially careful with `equals`/`hashCode`.** If mutated fields affect `equals()` or `hashCode()`, a hash-based set can enter an inconsistent state where membership lookups behave unexpectedly. When storing objects in a set, prefer stable identity keys; when deep immutability is required, use immutable value objects or copy elements according to your data model.

## 6. Java 17+ Example: Views, Mutable Elements, and Building a New Set

Save as **`SetCopySemanticsDemo.java`**:

```java
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class SetCopySemanticsDemo {
    static final class Ticket {
        private final int id;
        private String status;

        Ticket(int id, String status) {
            this.id = id;
            this.status = status;
        }

        String status() {
            return status;
        }

        void setStatus(String status) {
            this.status = status;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Ticket t && t.id == id;
        }

        @Override
        public int hashCode() {
            return Integer.hashCode(id);
        }
    }

    public static void main(String[] args) {
        var backing = new LinkedHashSet<>(List.of("A", "B"));
        var snapshot = Set.copyOf(backing);
        var view = Collections.unmodifiableSet(backing);

        backing.add("C");
        System.out.println("snapshotOld="
                + snapshot.equals(Set.of("A", "B")));
        System.out.println("viewTracks="
                + view.equals(Set.of("A", "B", "C")));

        var copyOfDuplicates = Set.copyOf(List.of("A", "A", "B"));
        System.out.println("duplicateSize=" + copyOfDuplicates.size());

        var ticket = new Ticket(101, "draft");
        var items = Set.copyOf(Set.of(ticket));
        items.iterator().next().setStatus("approved");

        System.out.println("elementUpdated=" + ticket.status());
        System.out.println("sameReference="
                + (items.iterator().next() == ticket));

        var mutableCopy = new HashSet<>(snapshot);
        mutableCopy.remove("A");
        mutableCopy.add("D");
        var updated = Set.copyOf(mutableCopy);

        System.out.println("rebuildOriginal="
                + snapshot.equals(Set.of("A", "B")));
        System.out.println("rebuildUpdated="
                + updated.equals(Set.of("B", "D")));
    }
}
```

```bash
javac --release 17 SetCopySemanticsDemo.java
java SetCopySemanticsDemo
```

**Stdout:**

```text
snapshotOld=true
viewTracks=true
duplicateSize=2
elementUpdated=approved
sameReference=true
rebuildOriginal=true
rebuildUpdated=true
```

Points confirmed:

- `Set.copyOf(backing)` creates a set that does not reflect subsequent structural modifications to the source; `Collections.unmodifiableSet(backing)` is a **view that blocks modification through the view**, yet still observes direct changes to `backing`.
- `Set.copyOf` from a collection with duplicate elements remains valid, keeping one equivalent element under the `Set` contract.
- `Ticket` has a mutable `status` field while `id` is fixed. `equals`/`hashCode` depend solely on `id`, so changing `status` does not alter element identification rules in the set.
- `sameReference=true` shows `Set.copyOf` does not deep-copy objects. This compares **the individual `Ticket` element** to illustrate shared references, **not** identity between two `Set` objects.
- `mutableCopy` is a new `HashSet` and can be updated. `updated` contains B, D; the original `snapshot` still contains A, B.

**Important distinction:** an unmodifiable view also forbids `iterator.remove()` through the view. Yet it reflects changes to the backing set made elsewhere; so do not treat `Collections.unmodifiableSet` as a snapshot equivalent to `Set.copyOf`.

## 7. Safe Update Workflow

### 7.1. Copy to a Mutable Set, Modify, Then Create a New Result

```java
Set<String> oldPermissions = Set.copyOf(List.of("READ", "WRITE"));

var working = new HashSet<>(oldPermissions);
working.remove("WRITE");
working.add("EXPORT");

Set<String> newPermissions = Set.copyOf(working);
```

This is a code snippet inside a method, requiring imports for `Set`, `List`, and `HashSet`.

When finished:
- `oldPermissions` still contains READ, WRITE;
- `newPermissions` contains READ, EXPORT;
- `working` is a mutable buffer confined to building the result;
- do not attempt to cast an unmodifiable Set to `HashSet` to mutate internal implementations.

If an application updates a very large set frequently, copying repeatedly can be costly. Choose an appropriate state-management design and snapshot-publishing point. This pattern is clean for updates at suitable scales.

### 7.2. Wrap as a Function Returning a New Set

```java
static Set<String> without(Set<String> source, String removed) {
    var mutable = new HashSet<>(source);
    mutable.remove(removed);
    return Set.copyOf(mutable);
}
```

This is an illustrative method inside a class, requiring imports for `Set` and `HashSet`. It does not modify `source` and returns an unmodifiable set to the caller.

### 7.3. Filtering with a Stream

`removeIf` modifies the target collection; a stream's `filter` can be used to create a different collection:

```java
Set<String> active = oldPermissions.stream()
        .filter(value -> !"WRITE".equals(value))
        .collect(Collectors.toUnmodifiableSet());
```

This snippet requires `java.util.stream.Collectors` and the declared `oldPermissions` variable. `Collectors.toUnmodifiableSet()` has existed since **Java 10**. It returns an unmodifiable set with no guaranteed iteration order and may keep an arbitrary representative if the stream yields elements equal by `equals`.

When the goal is an ordered list that may contain duplicates, a `Set` may not be the right structure. Choose a `List` or an explicitly ordered representation rather than forcing `Set.copyOf` to act as a sorting tool.

## 8. Distinguishing Read-Only, Unmodifiable, and Immutable

Three related yet distinct concepts:

- **Read-only view via one reference:** recipients cannot modify through the view reference, while the backing collection may still be mutated elsewhere. Example: `Collections.unmodifiableSet(backing)`.
- **Unmodifiable set with a structural snapshot:** cannot be modified through the result; structural changes to the source after `Set.copyOf` are not reflected in the result.
- **Deep immutability:** both the collection **and** the contents of element objects (and related nested objects) cannot change. `Set.copyOf` **does not automatically provide** this.

If the set holds only `String`s or suitably immutable value objects, the result can serve as a very stable value set. If it holds mutable entities or cache objects, evaluate how much stability the API truly promises.

To protect invariants, do not mutate fields determining `equals`/`hashCode` of an element while it resides in a set, even a structurally unmodifiable set.

## 9. Null, Duplicate Elements, and Iteration Order

### Null

`Set.copyOf(null)` or `Set.copyOf` on a collection containing `null` throws `NullPointerException`.

```java
var source = new HashSet<String>();
source.add(null);
Set.copyOf(source); // NullPointerException
```

This is an illustrative snippet intentionally throwing an exception. If input data can be `null`, handle it according to the business contract **before copying** rather than catching the exception and silently dropping data.

### Duplicates

`Set.copyOf` can take `List.of("A", "A", "B")` and create a set containing A, B. With two distinct objects equal under `equals`, the implementation is permitted to keep any one of the equivalent objects. Therefore, do not rely on input order to decide which "representative object" remains.

### Order

The iteration order of an unmodifiable set created by `Set.copyOf` **is not guaranteed**, even when the source is a `LinkedHashSet`. Do not assert `iterator.next()` returns the first inserted element; nor compare `toString()` against a fixed order of names.

To test contents, use `Set.equals` or check `containsAll` paired with `size`. If data must be displayed in order, transform to a `List` with deterministic sorting or encounter order.

### Identity

The `Set.copyOf` result is a set value that the implementation may reuse. Avoid checking object identity between sets or synchronizing on this set. Focus on the **membership and unmodifiability contract**, not the implementation class.

## 10. The Iterator Interface Does Not Grant Modification Rights in Every Collection

`Iterator.remove()` in general is an **optional operation**. Thus:
- A mutable `HashSet`'s iterator may permit removing the last visited element per iterator rules.
- `Set.copyOf`'s iterator does not permit it.
- `Collections.unmodifiableSet(backing)`'s iterator does not permit it either, even though `backing` can be modified directly elsewhere.

Do not write generic code assuming every `Iterator` has a working `remove()`. If a method accepts an arbitrary `Collection<E>`, consider the mutability contract it requires; if it needs to mutate, take a mutable abstraction with clear ownership or build a new mutable copy.

**Distinction from `ListIterator`:** `ListIterator.set` replaces the element at a position in a List and `ListIterator.add` inserts into a List. Those are operations tied to `List` semantics and do not exist on `Set.iterator()`.

## 11. Testing the Contract and Exceptions

Tests should target behavior:
1. Elements can be read.
2. Mutators on the resulting set are blocked.
3. The iterator cannot remove.
4. Structural snapshots do not change with the source.
5. No reliance on order or identity.
6. If mutable objects exist, `equals`/`hashCode` keys are designed clearly.

Simple Java pattern, placed in a method importing `Set`/`List`:

```java
var frozen = Set.copyOf(List.of("A", "B"));

if (!frozen.equals(Set.of("A", "B"))) {
    throw new AssertionError("Incorrect members");
}

var it = frozen.iterator();
it.next();

boolean blocked = false;
try {
    it.remove();
} catch (UnsupportedOperationException expected) {
    blocked = true;
}

if (!blocked) {
    throw new AssertionError("Iterator allowed removal");
}
```

In JUnit you can use `assertThrows(UnsupportedOperationException.class, it::remove)`, though that is a **framework snippet** requiring a test class and JUnit dependency. The verification goal remains the same.

**Do not write:**
- Assertions on `Set.copyOf` element order via `toString()`.
- `Set.copyOf(source) != source` checks to prove a copy happened.
- Casts of the result to a concrete implementation like `HashSet` to "enable" mutation.
- Abusive `try`/`catch` blocks swallowing `UnsupportedOperationException` in business logic.

## 12. Interaction with Concurrency and Source Collections

`Set.copyOf` provides no general guarantee of reading an **atomic** snapshot if another thread is concurrently modifying the source collection. Some mutable collection iterators are fail-fast; concurrent collections may use different traversal semantics.

When a consistent snapshot is needed in a concurrent environment, keep the source stable during copying via synchronization or a data structure with an appropriate contract. Once copied, the resulting set forbids structural changes via its API; yet that **does not make all element objects thread-safe**.

## 13. Common Confusions

| Confusion | Accurate Understanding and Fix |
|---|---|
| "`Set.copyOf` allows removal via iterator because it only blocks direct `remove`." | `iterator.remove()` also throws `UnsupportedOperationException`. |
| "`removeIf` only filters, so it works on an unmodifiable set." | It is a mutator; to filter, create a new result. |
| "`Iterator` has `set` and `add`." | No. Those two methods belong to `ListIterator`, not `Iterator`. |
| "Since the set cannot be modified, elements are immutable too." | No. `Set.copyOf` does not deep-copy elements. |
| "Modifying an element object via iterator is the same as removing/adding in the Set." | An object's setter and a Set's mutator are two different actions. |
| "`Collections.unmodifiableSet` creates an independent snapshot." | It is a view; changes to the backing set can be reflected. |
| "`Set.copyOf` automatically preserves insertion order of a source `LinkedHashSet`." | No iteration order guarantee exists on the result. |
| "If input has duplicates, `Set.copyOf` throws like `Set.of`." | `Set.copyOf` keeps one equivalent representative; `Set.of` rejects duplicates. |
| "Creating an unmodifiable set preserves external object identity." | The result may reuse an instance; do not rely on Set identity. |
| "Changing a property used in `hashCode` is harmless when the set is unmodifiable." | Can break membership invariants; avoid mutating identifying keys. |
| "To modify, cast to `HashSet`." | Create `new HashSet<>(existingSet)` and modify the new copy. |

## 14. Code Review Checklist

- [ ] Does the method returning this set intend to provide an **unmodifiable snapshot**?
- [ ] Are any consumers calling `add`, `remove`, `clear`, `removeIf`, or `iterator.remove`?
- [ ] Does the code confuse `Iterator` with `ListIterator` and need positional element replacement?
- [ ] Can the source collection contain `null` or elements equal under `equals`?
- [ ] Does any code assume a specific iteration order from `Set.copyOf`?
- [ ] Do element objects have mutable fields participating in `equals`/`hashCode`?
- [ ] If updates are needed, does the code build a new mutable copy and return a new snapshot?
- [ ] Is `Set.copyOf` properly distinguished from `Collections.unmodifiableSet` when the source can still change?
- [ ] Do tests verify mutators/iterator removal and compare by membership rather than order?
- [ ] Does anything assume object identity or depend on the implementation class name of an unmodifiable set?

A common pattern is keeping a mutable set in state management and **exposing `Set.copyOf` at API boundaries** when callers must not alter membership. If callers genuinely need mutation rights, express that grant clearly or return an independent mutable copy; avoid ambiguous APIs that fail at runtime.

## 15. Review Questions

**1.** Does `Set.copyOf(List.of("READ", "WRITE")).add("ADMIN")` succeed?

**Answer:** No. The result is an unmodifiable set; `add` throws `UnsupportedOperationException`.

**2.** Why does `iterator.next()` succeed while `iterator.remove()` fails?

**Answer:** `next` is a read operation; `remove` is an optional mutator, unsupported by `Set.copyOf`'s iterator.

**3.** Can `iterator.set("ADMIN")` be used?

**Answer:** `Iterator` has no such method. To alter membership, create a new mutable set and use `remove`/`add`.

**4.** Is `removeIf` equivalent to `stream().filter(...)`?

**Answer:** No. `removeIf` mutates the target collection; `filter` produces a stream of selected elements to collect into another collection.

**5.** Why can `items.iterator().next().setStatus("done")` succeed even though `items` was created with `Set.copyOf`?

**Answer:** It invokes a setter on a mutable element object, not changing set membership. However, ensure you do not break `equals`/`hashCode` invariants.

**6.** An element is added to a mutable source set after `Set.copyOf`; does the resulting set follow the change?

**Answer:** No, regarding membership. It is not an unmodifiable view of the backing collection.

**7.** Does `Set.copyOf(List.of("A", "A", "B"))` throw `IllegalArgumentException` like `Set.of("A", "A")`?

**Answer:** No. `copyOf` accepts a source collection with duplicates and produces a set containing the two values A, B.

**8.** How do you remove WRITE and add EXPORT while preserving the original set?

**Answer:** `var m = new HashSet<>(original); m.remove("WRITE"); m.add("EXPORT"); var updated = Set.copyOf(m);`.

**9.** Should you assert that the first element of an iterator from `Set.copyOf` is the first element of a source `LinkedHashSet`?

**Answer:** No. The iteration order of the resulting set is not guaranteed.

**10.** Does `Set.copyOf` guarantee concurrent element object mutations are thread-safe?

**Answer:** No. It does not deep-copy elements and does not coordinate concurrent access.

## 16. Official Documentation

- [Oracle Java SE 17 — `Set`, Unmodifiable Sets section](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html): `Set.copyOf` (Since: 10), blocking mutators, `null`, duplicates, order, and value-based semantics.
- [Oracle Java SE 17 — `Iterator`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Iterator.html): `hasNext`, `next`, `remove`, `forEachRemaining`.
- [Oracle Java SE 17 — `Collection`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html): unmodifiable collections, mutators, and unmodifiable views.
- [Oracle Java SE 17 — `Collections.unmodifiableSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)): read-only view reflecting the backing set.
- [Oracle Java SE 17 — `ListIterator`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ListIterator.html): distinguishing `add`/`set` methods of a list iterator.
- [Oracle Java SE 17 — `Collectors.toUnmodifiableSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()): creates an unmodifiable set from a stream, added in Java 10.
- [OpenJDK — JEP 269](https://openjdk.org/jeps/269): background on `Set.of` factory methods from Java 9.

**Takeaway:** `Set.copyOf` allows **reading and iterating** via `Iterator`, while forbidding set modification via `add`/`remove`/`clear`/`removeIf` or `iterator.remove()`. `Iterator` does not have `set`/`add`. To change membership, **create a new mutable set and publish a new `Set.copyOf`**. If elements are mutable objects, object mutation can still happen and requires keeping `equals`/`hashCode` under control.

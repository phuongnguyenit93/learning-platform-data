# Designing Objects That Return Lists Using `List.copyOf` — Java 10+

## 1. The Design Problem: How to Return Data Without Exposing Internal State?

In a Java application, business objects frequently hold lists:

- A shopping cart returns a list of items.
- An order returns its line items.
- A study schedule returns enrolled sessions.
- A configuration object returns a list of access permissions.
- A service result returns a list of DTOs.
- A state snapshot is passed between application layers.

If a getter returns an internal `ArrayList` directly, the caller can mutate it:

```java
// ANTI-PATTERN ILLUSTRATION: not a standalone source file.
public final class BadOrder {
    private final List<String> itemCodes = new ArrayList<>();

    public List<String> getItemCodes() {
        return itemCodes; // Exposes the internal mutable reference directly.
    }
}

// A caller can write:
order.getItemCodes().clear(); // Mutates BadOrder's state.
```

This violates **encapsulation**: merely reading the getter's return value lets external code alter data the object is responsible for managing. If the object maintains invariants (for instance, an order must contain at least one item or the total quantity must stay in sync), a caller can break those invariants without going through validation.

Starting in **Java 10**, `List.copyOf(Collection<? extends E>)` provides a concise way to create an **unmodifiable list** containing the source collection's elements in iteration order. It helps establish clear **data-ownership boundaries** when a constructor accepts a collection from a caller and when a public API returns a list.

The standard pattern:

```java
// Pattern applicable when elements are sufficiently immutable.
private final List<Item> items;

public OrderSnapshot(Collection<? extends Item> source) {
    this.items = List.copyOf(source);
}

public List<Item> items() {
    return items;
}
```

**Core point:** `List.copyOf` protects the **structure of the list**, but **does not automatically make element objects immutable**. If `Item` is mutable, a getter can still expose state through `items().get(0).set...`. This lesson distinguishes both layers clearly so you avoid a design that only "looks immutable."

## 2. Learning Objectives and Current Java Scope

After this lesson, you can:

1. Explain the exact contract of `List.copyOf` since Java 10.
2. Design objects with a `private final List<T>` field copied in the constructor.
3. Return a `List<T>` from a getter without exposing a modifiable list.
4. Understand how a snapshot differs from an unmodifiable **view**.
5. Test mutating the source after the constructor has run.
6. Distinguish structural mutation from element-state mutation.
7. Recognize that `List.copyOf` performs only a **shallow copy** of element references.
8. Choose immutable elements (such as a record containing `String` and primitives) for reliable snapshots.
9. Copy or project mutable elements into immutable DTOs when required.
10. Protect nested lists with `List.copyOf` at each level.
11. Handle `null` collections and `null` elements according to the API contract.
12. Understand preservation of iteration order and duplicate elements.
13. Distinguish `List.copyOf`, `List.of`, `Collections.unmodifiableList`, and `ArrayList`.
14. Compare `Stream.toList` and `Collectors.toUnmodifiableList` on modern JDKs.
15. Design object versioning with `withItem` without mutating the old object.
16. Avoid redundant copying inside the getter of an immutable object.
17. Understand the limitation when the source is mutated **concurrently** while copying.
18. Avoid relying on `==`, `System.identityHashCode`, or the monitor of value-based lists.
19. Write unit tests for the "no structural mutation" contract.
20. Compile and run a complete demo using Java 17+ with verified stdout.
21. Distinguish Java 10 `List.copyOf` from Java 16+ `record` and `Stream.toList`.
22. Deliver an API contract, common pitfalls, implementation checklist, and performance measurement approach.

**Update note:** Oracle **Java SE 26 `List.copyOf`** still documents the behavior described here. This lesson does not depend on preview APIs, legacy libraries, or unguaranteed internal JVM details.

## 3. Exact Contract of `List.copyOf`

API signature:

```java
static <E> List<E> copyOf(Collection<? extends E> coll)
```

According to Java SE 26, the method:

- Returns an **unmodifiable List** containing the elements from `coll` in the **iteration order** of the source collection.
- **Does not allow `coll` to be `null`**.
- **Does not allow any element of `coll` to be `null`**.
- If the source collection is modified **after** copying, the returned list **does not reflect** those structural changes.
- `UnsupportedOperationException` is thrown when a caller attempts to mutate the unmodifiable list (e.g., `add`, `remove`, `set`).
- If the input is already a suitable immutable/unmodifiable list, the implementation **may reuse that instance** rather than allocating a new one; it does not guarantee a fresh object allocation on every call.
- The result is a **value-based list**: code must not rely on reference identity to distinguish lists with equal contents.

```java
List<String> source = new ArrayList<>(List.of("a", "b"));
List<String> result = List.copyOf(source);

source.add("c");
System.out.println(result); // [a, b]
```

This is an **illustrative snippet** (requiring imports for `java.util.List` and `java.util.ArrayList`); Section 10 provides a standalone program.

### What Exactly Does "Unmodifiable" Mean?

It means you cannot modify **which element occupies which position in the list**, such as adding, removing, or replacing an element reference.

**However:** if the list holds `MutableNote`, a caller can still call `list.get(0).rename("new")` and mutate that element object's state.

Thus:

```text
List.copyOf
     |
     +--> blocks add/remove/set/clear on the List
     +--> blocks later structural changes to the source
     |
     x--> DOES NOT deep-copy element objects
     x--> DOES NOT freeze the state of mutable elements
```

This is the single most important takeaway when designing objects that return lists.

## 4. Designing Data-Ownership Boundaries

A snapshot object should follow this model:

```text
Caller A owns the original ArrayList
       |
       | new OrderSnapshot(callerList)
       v
Constructor:
    validate constraints
    List.copyOf(callerList)
       |
       v
OrderSnapshot owns an unmodifiable List
       |
       | items() returns List from snapshot
       v
Caller B can only read the List
    - cannot add/remove/set
    - cannot alter Caller A's snapshot
```

**Both directions must be protected:**

1. **Input boundary:** the caller constructing the object can no longer alter the object's state by mutating the input collection after construction.
2. **Output boundary:** a caller reading the getter cannot alter the object's state by mutating the returned collection.

If you only enforce step (2) by wrapping a view, without enforcing step (1), the object can still be mutated "silently" through the external source collection.

### Invariants Worth Protecting

Suppose `OrderSnapshot` has already validated:

- Item code is non-blank.
- Quantity > 0.
- The list stays in the exact order.
- Other business logic has computed the total quantity.

If a caller could alter internal data after validation, those invariants would break.

**Solution:** use a snapshot list and sufficiently immutable element types. When an update is needed, construct a new version with validation applied again.

## 5. Standard Constructor and Getter Design

A solid pattern:

```java
// Inside a class importing java.util.Collection, List, Objects.
public final class OrderSnapshot {
    private final List<Item> items;

    public OrderSnapshot(Collection<? extends Item> source) {
        Objects.requireNonNull(source, "source");
        this.items = List.copyOf(source);
    }

    public List<Item> items() {
        return items;
    }
}
```

This is an **abbreviated pattern**; the `Item` type and imports are needed for a complete file. In the full program, `Item` is a record with immutable components and validation.

### Why Copy in the Constructor?

- The constructor is where the object takes **ownership of a snapshot** of the input.
- No reference is retained to the caller's `ArrayList`.
- Any `source.add(...)` or `source.set(...)` **after construction** does not alter the snapshot list.
- The unmodifiable structure prevents mutation through the getter.

### Why Does the Getter Simply `return items`?

Because `items` is already controlled and structurally unmodifiable. If the elements are also immutable, returning the same list as a **read-only value** is reasonable; calling `List.copyOf(items)` on every getter invocation is unnecessary.

**Caution:** "the getter can return the list directly" holds only when the object has snapshotted the source and the elements do not expose dangerous mutable state. With mutable elements or a backing view, returning directly still leaks state.

### Why Use `List<Item>` for Both Field and Return Type?

Clients should depend on the `List` **interface** rather than a concrete `ArrayList` class. That clearly expresses an ordered-data contract, allows changing implementations, and avoids accidentally promising mutability.

Do not declare the getter as returning `ArrayList<Item>` when you want an unmodifiable result, because `List.copyOf`'s implementation need not be `ArrayList`.

## 6. Distinguishing `List` vs. `Collection` as Input

`copyOf`'s signature accepts `Collection<? extends E>`, not strictly `List<E>`. Thus it can copy from:

- `ArrayList`.
- `LinkedList`.
- `LinkedHashSet`.
- Another collection providing stable traversal.

Example:

```java
Collection<String> source = new LinkedHashSet<>(
        List.of("B", "A", "C"));
List<String> copied = List.copyOf(source);
```

Because `LinkedHashSet` iterates in insertion order, `copied` receives `B, A, C`.

**Do not assume every `Set` has a stable order.** `HashSet` makes no iteration-order guarantee. `List.copyOf` **preserves the current iteration order of the source**, rather than sorting. If the API requires a specific order, sort before copying or use a source with a well-defined ordering.

### Why Use Generic `? extends Item`?

The constructor can accept collections containing subtypes of `Item` when the element type allows subtypes, without forcing callers to hold an exact `Collection<Item>`.

In this lesson, `Item` is a record (final), so it has no subtypes; the wildcard still illustrates `List.copyOf`'s generic API and helps learners read standard library signatures. If a domain strictly uses this record, `Collection<Item>` is also a valid, simpler API choice.

## 7. Preserving Order and Duplicate Elements

A list can contain duplicate elements, such as repeated line items in a history:

```java
List<String> source = List.of("A", "B", "A");
List<String> snapshot = List.copyOf(source);

// snapshot: [A, B, A]
```

`List.copyOf` **is not `Set.copyOf`**:

- Does not deduplicate.
- Does not merge elements by `equals`.
- Does not sort automatically.
- Does not drop the second `A`.
- Preserves the traversal order of the source `Collection`.

If the business domain requires uniqueness, design a dedicated rule—such as checking for duplicates before snapshotting or using a `Set` with the proper contract. **Do not replace `List.copyOf` with `Set.copyOf` just to make the result unmodifiable**: that changes data semantics.

### List Order vs. Unordered Source Order

`List.copyOf(hashSet)` does not guarantee the same order across JVM runs if `hashSet` itself has no stable encounter order. What **is guaranteed** is that the list follows the order actually yielded by the source iterator at the time of copying.

If API output is displayed to users in a specific order, **sort the source first**:

```java
List<String> ordered = source.stream()
        .sorted()
        .toList(); // Java 16+, unmodifiable list.
```

`Stream.toList()` is a Java 16+ API; do not mistake it for an API introduced in Java 10.

## 8. "Container" Immutability vs. "Element" Immutability

Consider:

```java
final class MutableNote {
    private String text;

    MutableNote(String text) {
        this.text = text;
    }

    void rename(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }
}
```

If stored:

```java
MutableNote note = new MutableNote("draft");
List<MutableNote> notes = List.copyOf(List.of(note));

note.rename("published");
System.out.println(notes.get(0).text()); // published
```

**There is no contradiction** with the `List.copyOf` contract. The snapshot holds a **reference to the same `note`**; it only prevents changing which reference sits at index 0.

### Design Rule

If an object is called an **immutable snapshot** in the sense that users expect its contents never to change, you need:

- Truly immutable element types, **or**
- Projection/mapping into immutable DTOs, **or**
- Defensive copying of **each element**, if the library/type supports semantically valid cloning/copying.

An unmodifiable `List<MutableNote>` is **not enough** to promise "snapshot contents never change."

### Why `record` Also Requires Thought

Records in Java are described as **shallowly immutable**. A record with `String` and `int` components is usually convenient for an immutable DTO. However, a record with a `List<T>` or array component can still hold mutable data.

Example:

```java
// Inside a file importing java.util.List.
record UnsafeResponse(List<String> codes) {
    // No defensive copy: caller can mutate the source list.
}
```

To protect it:

```java
record SafeResponse(List<String> codes) {
    SafeResponse {
        codes = List.copyOf(codes);
    }
}
```

This is **Java 16+ record illustrative code**, not a language feature that existed in Java 10. `List.copyOf` is the part available since Java 10.

## 9. Nested Lists: Must Protect Every Level

`List.copyOf` on an outer list only freezes the **outer structure**.

```java
List<String> inner = new ArrayList<>(List.of("x"));
List<List<String>> outer = List.copyOf(List.of(inner));

inner.add("y");
System.out.println(outer.get(0)); // [x, y]
```

The outer list forbids `outer.add(...)`, yet the inner list can still be mutated.

If both levels must be unmodifiable and isolated from source mutations, snapshot **each inner list** and then snapshot the outer list:

```java
List<List<String>> safeOuter = List.copyOf(
        source.stream()
              .map(List::copyOf)
              .toList()
);
```

This code illustrates the case where `source` is an appropriate `Collection<List<String>>` and inner lists contain no nulls. On Java 17+, `Stream.toList` works. The outer `List.copyOf` may be redundant if the intermediate result is already an unmodifiable list of snapshotted inner values, but it is used here to emphasize the output contract and identical null policy.

**Do not call this a general deep copy for arbitrary object graphs.** It only copies two list levels and retains references to the `String` elements (`String` itself is immutable). If elements are `MutableUser`, deeper handling is required.

### A Record Containing a Nested List

```java
record MatrixView(List<List<String>> rows) {
    MatrixView {
        rows = List.copyOf(
                rows.stream()
                    .map(List::copyOf)
                    .toList());
    }
}
```

This is also a Java 17+ illustrative snippet (imports needed). It protects the structure of both levels, though it does not enforce all business invariants (such as every row having equal length); the constructor needs corresponding validation if the contract requires it.

## 10. Complete Java 17+ Example: Snapshot Design, Getter, and New Versions

Create the file **`ListCopyOfReturnDesignDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class ListCopyOfReturnDesignDemo {
    public record Item(String code, int quantity) {
        public Item {
            Objects.requireNonNull(code, "code");
            if (code.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("invalid item");
            }
        }
    }

    public static final class OrderSnapshot {
        private final List<Item> items;

        public OrderSnapshot(Collection<? extends Item> source) {
            this.items = List.copyOf(Objects.requireNonNull(source, "source"));
        }

        public List<Item> items() {
            return items;
        }

        public OrderSnapshot withItem(Item item) {
            Objects.requireNonNull(item, "item");
            List<Item> next = new ArrayList<>(items);
            next.add(item);
            return new OrderSnapshot(next);
        }

        public int totalQuantity() {
            return items.stream().mapToInt(Item::quantity).sum();
        }
    }

    public static final class MutableNote {
        private String text;

        public MutableNote(String text) {
            this.text = Objects.requireNonNull(text, "text");
        }

        public void rename(String text) {
            this.text = Objects.requireNonNull(text, "text");
        }

        public String text() {
            return text;
        }
    }

    public record NoteView(String text) {
        public NoteView {
            Objects.requireNonNull(text, "text");
        }
    }

    private static String codes(List<Item> items) {
        return items.stream().map(Item::code).collect(Collectors.joining(","));
    }

    private static boolean unsupported(Runnable task) {
        try {
            task.run();
            return false;
        } catch (UnsupportedOperationException expected) {
            return true;
        }
    }

    private static boolean nullRejected(Runnable task) {
        try {
            task.run();
            return false;
        } catch (NullPointerException expected) {
            return true;
        }
    }

    public static void main(String[] args) {
        List<Item> input = new ArrayList<>(List.of(
                new Item("A", 2), new Item("B", 1), new Item("A", 2)));
        OrderSnapshot snapshot = new OrderSnapshot(input);

        System.out.println("original=" + codes(snapshot.items()));
        System.out.println("originalQuantity=" + snapshot.totalQuantity());
        input.set(0, new Item("Z", 9));
        input.add(new Item("C", 4));
        System.out.println("sourceAfterEdit=" + codes(input));
        System.out.println("snapshotAfterEdit=" + codes(snapshot.items()));
        System.out.println("addRejected=" + unsupported(
                () -> snapshot.items().add(new Item("X", 1))));
        System.out.println("setRejected=" + unsupported(
                () -> snapshot.items().set(0, new Item("X", 1))));
        System.out.println("removeRejected=" + unsupported(
                () -> snapshot.items().remove(0)));
        System.out.println("clearRejected=" + unsupported(
                () -> snapshot.items().clear()));

        OrderSnapshot newer = snapshot.withItem(new Item("D", 5));
        System.out.println("newVersion=" + codes(newer.items()));
        System.out.println("oldVersion=" + codes(snapshot.items()));
        System.out.println("newQuantity=" + newer.totalQuantity());

        List<Item> liveView = Collections.unmodifiableList(input);
        List<Item> frozen = List.copyOf(liveView);
        input.add(new Item("E", 3));
        System.out.println("liveViewSize=" + liveView.size());
        System.out.println("frozenSize=" + frozen.size());
        System.out.println("snapshotSize=" + snapshot.items().size());

        MutableNote note = new MutableNote("draft");
        List<MutableNote> shallow = List.copyOf(List.of(note));
        List<NoteView> projected = List.copyOf(shallow.stream()
                .map(n -> new NoteView(n.text()))
                .collect(Collectors.toList()));
        note.rename("published");
        System.out.println("shallowMutableText=" + shallow.get(0).text());
        System.out.println("projectedImmutableText=" + projected.get(0).text());

        List<String> inner = new ArrayList<>(List.of("x"));
        List<List<String>> shallowNested = List.copyOf(List.of(inner));
        List<List<String>> deepNested =
                List.copyOf(List.of(List.copyOf(inner)));
        inner.add("y");
        System.out.println("shallowNested=" + String.join(",", shallowNested.get(0)));
        System.out.println("deepNested=" + String.join(",", deepNested.get(0)));
        System.out.println("deepNestedMutationRejected=" + unsupported(
                () -> deepNested.get(0).add("z")));

        System.out.println("nullElementRejected=" + nullRejected(
                () -> List.copyOf(Arrays.asList("x", null))));
        System.out.println("nullCollectionRejected=" + nullRejected(
                () -> List.copyOf((Collection<String>) null)));
        System.out.println("emptySize=" +
                List.copyOf(Collections.<String>emptyList()).size());
        Collection<String> orderedSet = new LinkedHashSet<>(List.of("B", "A", "C"));
        System.out.println("setIterationOrder=" + String.join(",", List.copyOf(orderedSet)));
        System.out.println("duplicatesPreserved=" +
                (List.copyOf(List.of("A", "A", "B")).size() == 3));
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 ListCopyOfReturnDesignDemo.java
```

Run:

```bash
java ListCopyOfReturnDesignDemo
```

**Exact stdout verified on JDK 24 targeting Java 17:**

```text
original=A,B,A
originalQuantity=5
sourceAfterEdit=Z,B,A,C
snapshotAfterEdit=A,B,A
addRejected=true
setRejected=true
removeRejected=true
clearRejected=true
newVersion=A,B,A,D
oldVersion=A,B,A
newQuantity=10
liveViewSize=5
frozenSize=4
snapshotSize=3
shallowMutableText=published
projectedImmutableText=draft
shallowNested=x,y
deepNested=x
deepNestedMutationRejected=true
nullElementRejected=true
nullCollectionRejected=true
emptySize=0
setIterationOrder=B,A,C
duplicatesPreserved=true
```

**Compatibility note:** `List.copyOf` has existed since Java 10. The demo uses `record` (Java 16+) to illustrate immutable element DTOs, so it requires a Java 17+ compiler target per the lesson's setup. All `List.copyOf` concepts apply equally to ordinary Java 10 classes.

### Three Key Groups in the Example

1. **`OrderSnapshot`**: constructor takes a mutable collection and creates a snapshot via `List.copyOf`; getter returns an unmodifiable list; `withItem` returns **a new object**.
2. **`MutableNote` / `NoteView`**: demonstrates keeping the reference of a mutable element, versus projecting data into an immutable DTO record before returning.
3. **Nested lists + null/ordering tests**: copying only the outer list is insufficient, nulls are rejected, duplicates are preserved, and iteration order is maintained.

All tests run in memory; no Docker, internet, database, or external libraries are needed.

## 11. Reading Each Part of the Demo's Stdout

### Group A — Protecting the Input Boundary

```text
original=A,B,A
originalQuantity=5
sourceAfterEdit=Z,B,A,C
snapshotAfterEdit=A,B,A
```

When creating the snapshot, the source has three elements: A(2), B(1), A(2). `OrderSnapshot` stores a new list in iteration order: `A,B,A`. Total quantity is 2 + 1 + 2 = 5.

Later, the caller mutates the source: replaces the first element with Z(9) and adds C(4). **The snapshot reflects neither the replacement nor the addition**, because the object's list was locked at construction time. This practically tests both constructor ownership and the API return value.

### Group B — Blocking Structural Mutation of the Output

```text
addRejected=true
setRejected=true
removeRejected=true
clearRejected=true
```

These operations:

- `add(...)`: add an element.
- `set(index,...)`: replace the reference at an index.
- `remove(index)`: remove an element.
- `clear()`: remove all elements.

are all rejected by the unmodifiable list with `UnsupportedOperationException`.

Do not test only `add` and forget `set`; a "fixed-size" list such as `Arrays.asList` forbids adding/removing yet **allows `set`**, making it insufficient for a read-only output contract.

### Group C — Creating a New Object Version

```text
newVersion=A,B,A,D
oldVersion=A,B,A
newQuantity=10
```

`withItem(new Item("D",5))`:

1. Copies elements of the old snapshot into a temporary `ArrayList`.
2. Adds the new item to the temporary list.
3. Constructs `new OrderSnapshot(next)` and applies `List.copyOf` again.
4. Returns a **new object**, without mutating the old object.

Both snapshots coexist simultaneously with independent list structures. This pattern is useful for event processing, versioned read models, or small immutable DTO structures when performance and memory have been evaluated.

### Group D — An Unmodifiable View Is Not a Snapshot

```text
liveViewSize=5
frozenSize=4
snapshotSize=3
```

`liveView = Collections.unmodifiableList(input)` merely wraps the source in a **view that prevents callers from mutating through the view**. Yet when `input.add(E)` runs, `liveView.size()` grows accordingly.

`frozen = List.copyOf(liveView)` captured a snapshot at the moment of copying; later source edits do not change `frozen`. The original `snapshot` still has three items.

### Group E — Shallow Element References

```text
shallowMutableText=published
projectedImmutableText=draft
```

`MutableNote` initially has text `draft`. `shallow` holds a reference to that object. After `note.rename("published")`, both `note` and `shallow.get(0)` report `published`.

`projected` holds a `NoteView` record **created from the `draft` state before renaming**, so it does not change. This is the **projection to an immutable DTO** pattern before publishing data.

### Group F — Nested Lists

```text
shallowNested=x,y
deepNested=x
deepNestedMutationRejected=true
```

Outer `List.copyOf` does not protect the inner list; nested copying protects the inner list's structure (with immutable `String` elements). Attempting to mutate the inner snapshot is rejected.

### Group G — Input Contract

```text
nullElementRejected=true
nullCollectionRejected=true
emptySize=0
setIterationOrder=B,A,C
duplicatesPreserved=true
```

- Null elements and a null collection are rejected.
- An empty collection yields a valid empty unmodifiable list.
- `LinkedHashSet` iterates `B,A,C`, so `List.copyOf` preserves that exact iteration order.
- Duplicates `A,A,B` are preserved per List semantics.

## 12. `List.copyOf` vs. `Collections.unmodifiableList`: Where They Differ Critically

Both APIs have valid purposes, but **their semantics are not interchangeable**.

| Aspect | `List.copyOf(source)` | `Collections.unmodifiableList(source)` |
| --- | --- | --- |
| Can callers mutate through the result? | No | No |
| Do later structural source edits show up? | **No** | **Yes**, the view reflects the backing list |
| Can it be called with any `Collection`? | Yes | Requires a `List` |
| Rejects null elements? | Yes | View depends on backing list; may contain null |
| Creates an independent structural snapshot? | Yes | No, if merely wrapping a mutable source |
| Deep-copies element objects? | No | No |
| When source is already an unmodifiable immutable list | May reuse instance | Creates wrapper/view per API semantics |
| Use for **constructor defensive copying** | Very suitable | Insufficient if caller retains the mutable source |
| Use when **wanting a view tracking the source** | No | Suitable if that is the contract |

**This table does not call `Collections.unmodifiableList` legacy.** It is a current API with valid use cases when the designer **intentionally wants a live read-only view**. It simply does not solve input aliasing when the goal is an immutable snapshot.

### Buggy Class Example

```java
// Wrong if the contract promises an immutable snapshot:
public final class BadSnapshot {
    private final List<String> codes;

    public BadSnapshot(List<String> source) {
        codes = Collections.unmodifiableList(source);
    }

    public List<String> codes() {
        return codes;
    }
}
```

The caller still holds `source` and can mutate it; `codes()` changes along with it.

**Short fix:**

```java
codes = List.copyOf(source);
```

If legacy business contracts require preserving null elements, `List.copyOf` is not a drop-in replacement; you must explicitly choose a different null policy or representation instead of silently dropping elements.

## 13. Comparing `List.copyOf`, `List.of`, and `ArrayList`

`List.of` was introduced in **Java 9**:

```java
List<String> fixed = List.of("read", "write");
```

It is convenient for creating an unmodifiable list **from explicitly listed elements**. `List.copyOf` was introduced in **Java 10**, convenient for **snapshotting an existing `Collection`**:

```java
List<String> copy = List.copyOf(existingCollection);
```

`new ArrayList<>(existingCollection)` creates a **modifiable copy**:

```java
List<String> writableCopy = new ArrayList<>(existingCollection);
writableCopy.add("new-item");
```

Choose by contract:

| Goal | Approach |
| --- | --- |
| Create an unmodifiable list from 2–3 elements | `List.of(...)` |
| Protect an API boundary from a source `Collection` | `List.copyOf(source)` |
| Need an independent mutable working buffer | `new ArrayList<>(source)` |
| Need a view non-mutable via handle with live updates | `Collections.unmodifiableList(source)` |
| Need a snapshot and later updates | `new ArrayList<>(snapshot)` → edit → `List.copyOf` |

**Do not assume `List.of(existingList)` equals `List.copyOf(existingList)`.** If `existingList` is a `List` object, `List.of(existingList)` typically creates a **single-element list containing that `List` itself**, depending on overload/type inference, rather than iterating its elements.

## 14. `Stream.toList` and `Collectors.toUnmodifiableList` on Modern JDKs

There are several ways to produce an unmodifiable list in modern Java, but version and contract boundaries matter.

### `Stream.toList()` — Java 16+

```java
List<String> result = source.stream()
        .map(String::trim)
        .toList();
```

- Unmodifiable result.
- Preserves encounter order if the stream is ordered.
- Does not guarantee implementation class or reference identity.
- **Can contain nulls** if the stream yields nulls; the Javadoc does not forbid nulls like `List.copyOf` does.
- Available since Java **16**, not Java 10.

### `Collectors.toUnmodifiableList()` — Java 10+

```java
List<String> result = source.stream()
        .map(String::trim)
        .collect(Collectors.toUnmodifiableList());
```

- Unmodifiable result.
- Preserves encounter order when the stream has encounter order.
- **Does not accept null elements**; explicitly stated in the Javadoc.
- Available since Java **10**.

### `List.copyOf(...)` — Java 10+

```java
List<String> result = List.copyOf(source);
```

- Accepts a `Collection`, no need to convert to a stream.
- Choose when you already have a collection to snapshot.
- Rejects null collections and null elements.
- If the collection is already a suitable unmodifiable list, may reuse it internally.

**Do not layer redundant copies "just to be safe."** For example, on Java 17, after `stream.toList()` when elements are already immutable and there is no extra null-rejection requirement, calling `List.copyOf` again may add no structural protection. Use one mechanism with a clear contract, and measure on hot paths.

### How `Collectors.toList()` Differs

`Collectors.toList()` makes **no guarantees** on implementation type, mutability, serializability, or thread safety. Even though it often returns an `ArrayList` today, never build a business contract on that implementation assumption.

When returning an unmodifiable DTO from a pipeline, `toUnmodifiableList()` or `toList()` (when the null policy fits) is the modern choice. When the input is already a `Collection`, `List.copyOf` is the direct approach.

## 15. Null Contract: Fail Explicitly Rather Than Filtering Silently

Java SE `List.copyOf` throws `NullPointerException` if:

- `coll == null`.
- At least one element in `source` is `null`.

```java
List.copyOf(null);                  // NPE
List.copyOf(Arrays.asList("x", null)); // NPE
List.copyOf(List.of());             // valid empty list
```

These are illustrative calls; to run them, place them inside a method with imports and exception handling. The full program directly verified both NPE cases.

### Choosing the Right Policy for Your Needs

**Contract A — `null` is an invalid input:**

```java
public OrderSnapshot(Collection<? extends Item> source) {
    this.items = List.copyOf(Objects.requireNonNull(source, "source"));
}
```

Advantage: fail-fast, callers immediately see bad data. `Objects.requireNonNull` gives a clear parameter name in the message; `List.copyOf` itself also rejects `null`.

**Contract B — a `null` collection means an empty list:**

```java
List<String> result = source == null ? List.of() : List.copyOf(source);
```

Use this only if **it is genuinely a business decision**, not a workaround to hide bugs. A buggy `null` source should not silently turn into "no data" unintentionally.

**Contract C — `null` elements carry meaning:**

Choose another representation (such as a DTO or `Optional` with explicit meaning) or a suitable collection implementation and design defensive copying differently. **Do not silently apply `filter(Objects::nonNull)`**, because doing so can drop data and alter list size/results without the caller knowing.

## 16. Mutable Elements: Copy Data into Value Types

In a domain model, elements may be mutable entities:

```java
final class UserEntity {
    private String displayName;

    String displayName() { return displayName; }
    void rename(String value) { displayName = value; }
}
```

If a service returns:

```java
return List.copyOf(users); // Only prevents list edits; still exposes mutable UserEntity.
```

then clients can still call `result.get(0).rename(...)` if the method is public or accessible. This is a **security/data-integrity risk** at application boundaries.

### Approach 1 — Return Immutable DTOs

```java
// Java 17+; types/variables illustrated outside a standalone program.
record UserView(String displayName) {
    UserView {
        Objects.requireNonNull(displayName);
    }
}

List<UserView> safeViews = users.stream()
        .map(user -> new UserView(user.displayName()))
        .collect(Collectors.toUnmodifiableList());
```

This creates **a new value object** per entity, reducing the risk of clients altering entity state.

### Approach 2 — Copy Each Element

If the element type has a proper copy constructor and no mutable nested references, you can transform:

```java
List<SafeElement> safe = List.copyOf(
        source.stream().map(SafeElement::copyOf).toList());
```

This is **API-design pseudocode**, since `SafeElement.copyOf` is not a JDK class; code must be defined for the real type. Ensure the copy constructor or copy method copies deeply enough for your requirements.

### Approach 3 — Expose a View Without Mutable Entities

If full entities should not be returned, the API can return only IDs, keys, or an immutable projection suited to the use case:

```java
List<String> ids = List.copyOf(
        entities.stream().map(Entity::id).toList());
```

This snippet assumes `Entity::id` exists and returns a non-null `String`; it is not a standalone program.

**Principle:** `List.copyOf` preserves element references; achieving value immutability requires designing the element type and nested references properly.

## 17. Records Returning Lists: Canonical Constructor Must Snapshot

A common API style on Java 17+:

```java
public record OrderResponse(List<Item> items) {
    public OrderResponse {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

This is an illustrative snippet in a project with `Item` and imports. Reassigning the parameter in a **compact canonical constructor** normalizes the value stored in the record component.

Without copying:

```java
public record UnsafeOrderResponse(List<Item> items) {}
```

a caller can pass `new UnsafeOrderResponse(mutable)` and then mutate `mutable` from outside. Record components are `final`, yet the list they reference can still be mutable.

### Record-Generated Getter

The record's `items()` accessor returns the component list. If the canonical constructor already snapshotted it and the element type is immutable, this works well: **no need to override the accessor just to re-copy on every call**.

Still, records are **shallowly immutable**, not guaranteeing that every component object is immutable. For instance, a record with a `byte[]`, `Date`, or `List<MutableEntity>` field needs additional defensive-copy policies.

### Validation

Constructors should validate business invariants as well:

```java
public record InvoiceLines(List<Item> items) {
    public InvoiceLines {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
        if (items.isEmpty()) {
            throw new IllegalArgumentException("invoice needs at least one line");
        }
    }
}
```

**Do not write validation assuming all collections must be non-empty.** If the contract allows empty lists, omit that restriction. Design depends on the domain.

## 18. Immutable Updates: Create a New Version Instead of Mutating the Returned List

A read-only public API sometimes still needs to support adding or removing items per business logic. **Do not** turn the getter into a mutation point for callers:

```java
// Avoid:
order.items().add(newItem);
```

Instead, provide a clear business method:

```java
public OrderSnapshot withItem(Item item) {
    Objects.requireNonNull(item, "item");
    List<Item> next = new ArrayList<>(items);
    next.add(item);
    return new OrderSnapshot(next);
}
```

Benefits:

- Validation stays centralized in constructors and business methods.
- The old snapshot remains unchanged.
- Versions can be compared, and snapshots can be passed across layers.
- Callers cannot alter state through the getter.
- The API explicitly conveys its behavior: returning **a new value**, not mutating in place.

### When Not to Snapshot on Every Update

If a list holds millions of elements and updates happen continuously, copying the entire list each time can be too expensive. In such cases:

- Use a mutable aggregate with controlled business methods, while **never exposing the backing list**.
- Or use persistent/structurally shared data structures if large-scale immutable updates are truly needed.
- Or emit snapshots at necessary read boundaries with proper synchronization.
- Measure memory allocations and latency before deciding.

**Never claim `List.copyOf` is always O(1).** When the source is modifiable, it typically iterates and copies *n* elements; implementations may reuse unmodifiable lists, but that is an optimization, not an identity guarantee.

## 19. Continuous-Read APIs: Copy in the Constructor or on Every Getter?

Two models:

**Model A — immutable snapshot object:**

```java
final class Snapshot {
    private final List<String> values;

    Snapshot(Collection<String> source) {
        values = List.copyOf(source);
    }

    List<String> values() {
        return values;
    }
}
```

If callers have no way to mutate `String` elements and the object never swaps the list reference, each getter call simply returns a handle to the unmodifiable list.

**Model B — mutable owner holding internal mutable state:**

```java
final class MutableStore {
    private final List<String> values = new ArrayList<>();

    // Synchronization is needed when multiple threads access this.
    public synchronized List<String> snapshot() {
        return List.copyOf(values);
    }

    public synchronized void add(String value) {
        values.add(Objects.requireNonNull(value));
    }
}
```

Here **the getter is named `snapshot()`** because every call captures the state at read time; synchronizing with write methods prevents copying an `ArrayList` while it is concurrently mutated.

**The two models have different contracts:** Model A is an immutable object; Model B is a mutable object whose read method returns an immutable snapshot each time. Choose according to update needs and cost.

Do not "optimize" Model B by returning `Collections.unmodifiableList(values)` and calling it a snapshot; that view will change whenever the store updates.

## 20. Concurrency and Safe Publication: Avoid Misunderstanding Thread Safety

Having a structurally unmodifiable `List.copyOf` helps with sharing, but **does not automatically make every concurrency scenario thread-safe**.

### Reasonable Case

`OrderSnapshot` in the demo:

- `final` class.
- `private final` list field.
- Assigned the snapshot in the constructor.
- Element `Item` is a validated record of `String` and primitive fields.
- No setters or in-place mutation paths.

When properly constructed and safely published, multiple threads can read the snapshot as an unchanging data value.

### Dangerous Case

Suppose Thread A runs `List.copyOf(sharedArrayList)` while Thread B concurrently executes `sharedArrayList.add(...)` or `clear()` without synchronization.

There is no guarantee that this copy is an **atomic snapshot** of a concurrently modified `ArrayList`. Inconsistent data or exceptions can occur depending on timing and implementation. `List.copyOf` **does not lock the source** and does not solve race conditions on its own.

**Correct approaches:**

- Copy under a lock synchronized with all writers.
- Or publish immutable snapshots via `volatile` / `AtomicReference` / proper safe publication.
- Or use a concurrency-specific collection with a well-defined snapshot traversal contract.
- If the source contains mutable elements, manage concurrency for those elements as well.

### Do Not Synchronize on a `List.copyOf` Object

Returned lists are **value-based**. Do not write:

```java
// Anti-pattern: the monitor of a value-based result must not be used as a lock.
synchronized (snapshot.items()) {
    // ...
}
```

Use a **dedicated lock object** or appropriate concurrency primitive. This matters in modern Java because the identity of value-based lists is not a stable API contract.

## 21. Values, References, and Identity of Returned Lists

An unmodifiable list from a factory may:

- Be a brand-new instance.
- Be a shared/reused instance.
- Be an internal implementation other than `ArrayList`.
- Have identical contents to another list with a different reference, or the same reference due to optimization.

Therefore, **do not test or rely on**:

```java
// Do not use as a design contract:
boolean alwaysDifferent = List.copyOf(source) != source;
```

If `source` is already a suitable unmodifiable list, Java SE allows the implementation to skip creating a new copy.

**Check contents and contract instead:**

```java
List<String> actual = List.copyOf(source);
boolean sameElements = actual.equals(List.of("a", "b"));
```

For `List`, `equals` compares order and element values. If element types are mutable, `equals`/`hashCode` results can still shift with element state; that is another reason element immutability matters.

### Avoid Identity Hashing or `IdentityHashMap`

Value-based lists should not be used in identity-sensitive operations like `==`, `System.identityHashCode`, `synchronized(list)`, or identity-based maps to drive business logic.

Unit tests should assert **semantic outcomes** (contents, ordering, behavior on mutation, input aliasing), rather than runtime class names or reference identity.

## 22. Performance and Memory: Copy at the Right Boundary

`List.copyOf` neither "always copies" nor "copies for free."

### Practical Considerations

- When input is a **modifiable collection**, creating a snapshot generally reads and stores element references into a new structure, with cost proportional to size.
- When input is already a suitable **unmodifiable list**, the implementation **may reuse the instance**.
- Creating an `OrderSnapshot` once per request can make more sense than repeating `List.copyOf` in every getter.
- If an API returns large data tens of thousands of times per second, allocation and GC overhead are worth measuring with realistic benchmarks.
- `List.copyOf` is a **shallow copy**: no per-element cloning cost, but also no deep-immutability guarantee.
- With nested structures, each additional snapshot layer adds proportional work and allocations.
- For a mutable working buffer, `new ArrayList<>(snapshot)` is usually appropriate before adding/removing, followed by `List.copyOf` when publishing the new version.

**Never make absolute benchmark claims** such as "`List.copyOf` is always faster" or "returning a list in a getter is O(1) on every JVM." Check your actual workload, JDK build, GC, and profiler.

### Counterproductive Optimizations That Cause Bugs

1. Dropping defensive copies to save one allocation → exposes input aliasing.
2. Copying in every getter despite an immutable field → redundant code and potential overhead.
3. Using an unmodifiable view as a snapshot → data keeps changing from the source.
4. Custom caching keyed by `==` on value-based lists → unstable contract.
5. Using `parallelStream` without checking encounter order and expecting `List.copyOf` to sort → wrong order.

Optimize only after defining the right API contract and gathering measurements.

## 23. Designing API Return Types and Documentation Contracts

A getter named `items()` alone does not fully describe the result. In a public API, Javadoc can state:

```java
/**
 * Returns the items captured when this snapshot was created.
 * The returned list is unmodifiable, preserves item order,
 * and does not reflect later changes to the input collection.
 *
 * @return unmodifiable list of immutable item values, never null
 */
public List<Item> items() {
    return items;
}
```

This is an **illustrative Javadoc snippet** in English. When `Item` is immutable, promising "immutable item values" is accurate. If elements are mutable entities, update the docs: **do not** promise immutable contents.

### Return `List`, Not `Collection`, When Order/Index Is Part of the Contract

- `List` communicates ordered data and indexed access.
- `Collection` is broader when ordering semantics are unnecessary.
- `Set` fits uniqueness, but do not substitute it for `List` when order or duplicates matter.

If callers only iterate, `Collection` may suffice, though `List.copyOf`'s result is specifically a `List` whose contract includes ordering.

### Serialization and API Transport

An unmodifiable `List.copyOf` **does not mean** a DTO is automatically serializable with every library or format. Some frameworks require public constructors, setters, or specific mapping strategies. **Do not remove defensive copying just because a JSON mapper needs to serialize**; configure the mapper/DTO properly and ensure deserialization goes through validation when the contract requires it.

## 24. Getters Returning Lists as DTOs Across Layers

A practical flow:

```text
Database / mutable repository entities
             |
             | read/validate
             v
Service: convert entity -> immutable DTO
             |
             | List.copyOf(...) / toUnmodifiableList()
             v
ReadModel / Response Object
  private final List<ItemView>
             |
             v
Controller / Caller / Other Thread
  reads List<ItemView> (cannot modify)
```

Design guidelines:

1. Do not expose mutable persistence entities if the contract expects a snapshot.
2. Project into DTOs whose fields expose no mutable state.
3. Keep only unmodifiable lists inside read models.
4. Route all business updates through commands/service methods rather than `response.items().add(...)`.
5. If versioning is needed, return a new response instead of mutating an old one.
6. If the domain permits mutable elements, document it clearly and apply suitable safeguards.

### Example with Permissions

A permission snapshot should look like:

```java
record PermissionView(String resource, String action) {
    PermissionView {
        Objects.requireNonNull(resource);
        Objects.requireNonNull(action);
    }
}
```

And:

```java
record PermissionResponse(List<PermissionView> permissions) {
    PermissionResponse {
        permissions = List.copyOf(permissions);
    }
}
```

These are separate **Java 17+ illustrative snippets**, not inside the main demo file. Real source code needs imports for `List` and `Objects`. They fit well when permission values do not mutate after creation.

**Important:** a read-only list **does not enforce authorization**. Controllers and services must still enforce access control under current policy; immutable DTOs only prevent aliasing and unintended mutation.

## 25. Testing the Contract by Behavior, Not Implementation Class

Minimum test suite for an object returning `List.copyOf`:

| Case | Expectation |
| --- | --- |
| Construct object with mutable `ArrayList` | Snapshot holds exact elements and order |
| Caller calls `add` on source after constructor | Snapshot unchanged |
| Caller calls `set` on source after constructor | Snapshot unchanged |
| Caller calls `add` on returned `List` | `UnsupportedOperationException` |
| Caller calls `set` on returned `List` | `UnsupportedOperationException` |
| Caller calls `remove`/`clear` | `UnsupportedOperationException` |
| Input collection is `null` | `NullPointerException` per contract |
| Input contains `null` | `NullPointerException` |
| Empty input | Empty unmodifiable `List` |
| Input has duplicates | Duplicates preserved |
| Input is `LinkedHashSet` | Iterator order preserved |
| Mutable element mutated elsewhere | Snapshot sees element change (shallow warning) |
| Element mapped to immutable DTO | Snapshot DTO unchanged |
| Nested list with only outer copied | Inner can be mutated |
| Nested list copied at every level | Inner snapshot unaffected by source |
| Update via `withItem` | Old snapshot preserved; new snapshot has new item |

### Do Not Test Class Types or Reference Identity

Avoid:

```java
assertTrue(result.getClass() == java.util.ArrayList.class);
assertNotSame(source, result);
```

`List.copyOf` does not promise an implementation class or a fresh identity. Test **unmodifiability and content semantics**, not "which instance was reused."

### Make Java Tests for "Non-Mutability" Explicit

With modern JUnit, you can use `assertThrows(UnsupportedOperationException.class, () -> list.add(...))`. To avoid a JUnit dependency so the demo runs on any JDK 17+, the demo uses an `unsupported(Runnable)` helper printing booleans from real behavior.

## 26. Common Programming Mistakes

### Mistake A — Returning the backing `ArrayList` directly

Callers can add/remove elements. **Fix:** design an immutable snapshot; never expose mutable internal lists.

### Mistake B — Using `Collections.unmodifiableList(source)` and treating it as a snapshot

It is a read-only **view** over `source`; if `source` changes, the view changes. **Fix:** `List.copyOf(source)` when the contract requires a snapshot.

### Mistake C — Using `List.copyOf` while elements are mutable entities

Freezes only list structure, not object state. **Fix:** immutable DTOs, per-element copying, and validation.

### Mistake D — A record with a `List` component that does not copy

Records are shallowly immutable and retain the mutable reference. **Fix:** compact canonical constructor using `List.copyOf`.

### Mistake E — Copying only the outer list for nested lists

Inner lists remain mutable. **Fix:** map `List::copyOf` across inner lists and snapshot the outer list.

### Mistake F — Swallowing `NullPointerException` and returning an empty List

Hides bad input. **Fix:** define the null policy in the API contract; map `null` to empty only when semantically intended.

### Mistake G — Silently filtering out `null` elements without telling the caller

Data, indices, and order change quietly. **Fix:** validate or use a proper representation instead of silent filtering.

### Mistake H — Using `Set.copyOf` to make an "immutable" list

Drops duplicates and changes ordering semantics. **Fix:** use `List.copyOf` when the domain requires a list.

### Mistake I — Expecting `List.copyOf` to sort automatically

It preserves iteration order without sorting. **Fix:** sort beforehand if the API requires it.

### Mistake J — Using `List.of(existingList)` intending to copy elements

Risks creating a list containing **a single `List` element** rather than a snapshot of elements. **Fix:** `List.copyOf(existingList)`.

### Mistake K — Treating `Arrays.asList` as read-only

`Arrays.asList` is fixed-size, yet allows `set` and reflects backing-array changes. **Fix:** `List.copyOf` when an unmodifiable snapshot is needed.

### Mistake L — Calling `List.copyOf` on every getter despite an already-snapshotted field

Adds no safety when elements are immutable; adds noise and potential overhead. **Fix:** copy at the constructor/boundary.

### Mistake M — Expecting `List.copyOf` to be thread-safe while the source is mutated

There is no atomic snapshot guarantee for an unsynchronized mutable source. **Fix:** use locks or safe snapshot publication semantics.

### Mistake N — Locking on the monitor of a returned `List`

Factory lists are value-based; identity-sensitive operations are unreliable. **Fix:** dedicated lock objects or concurrency primitives.

### Mistake O — Counting allocations using list reference identity

Factories may reuse instances. **Fix:** profile and benchmark instead of `==`.

### Mistake P — Using `Stream.toList` assuming it shares `List.copyOf`'s null policy

`Stream.toList` does not forbid nulls like `copyOf`; check data requirements. **Fix:** use `toUnmodifiableList` or `copyOf` when null rejection is required.

### Mistake Q — Returning a mutable `List` to a JSON API assuming the frontend cannot mutate it

"Clients won't mutate it" is not an internal safety boundary; Java-side business code can still mutate it. **Fix:** protect objects before serialization and maintain proper authorization.

### Mistake R — Relying on `HashSet` order for display ordering

Unstable. **Fix:** pick an ordered collection or sort before copying.

### Mistake S — Writing "deeply immutable" in Javadoc when elements are mutable

Violates the contract. **Fix:** use accurate wording or copy elements.

### Mistake T — Replacing every collection with `copyOf` without considering live-view needs

Some use cases want a view tracking the source. **Fix:** choose the right semantics; `Collections.unmodifiableList` remains a valid current API for live views.

## 27. Implementation Checklist Before Publishing an API

1. Who owns the input list?
2. Does the caller still hold a reference and can it mutate the source after construction?
3. Does the constructor call `List.copyOf` at the single boundary point?
4. Is the field `private final List<T>`?
5. Does the getter return an unmodifiable `List`?
6. Can anything reach a mutable backing list via another method?
7. Is the element type **genuinely immutable**?
8. If using a record, do components contain mutable references or arrays?
9. If elements are entities, were immutable projections/DTOs created?
10. Are there nested collections that need per-level copying?
11. Is the null-collection policy documented?
12. Does the null-element policy match `List.copyOf`?
13. Does the source collection have a well-defined iterator order?
14. Does the business domain require duplicates or uniqueness?
15. Are there business rules for item count, quantity, or order?
16. On updates, does the object produce a new version or allow controlled mutation via commands?
17. If the object is mutable, does the getter snapshot under proper synchronization?
18. Is a list being copied while another thread mutates the source?
19. Is the getter repeating unnecessary copies?
20. Does anything rely on the list's identity or implementation class?
21. Are `add`, `set`, `remove`, and `clear` tested to fail?
22. Is source mutation **after** construction tested?
23. Are mutable elements and nested lists tested?
24. Are duplicates, ordering, nulls, and empty inputs tested?
25. Is the unmodifiable list contract documented in Javadoc?
26. Was overhead measured if the list is very large or on a hot path?
27. Are the target JDK and API versions verified?
28. Are preview/legacy APIs avoided when targeting modern Java?

## 28. Practice Exercises

**Q1.** Which Java version introduced `List.copyOf`?

**Q2.** Does the API accept `Collection` or strictly `List`?

**Q3.** If the source contains `["A","B","A"]`, how many elements are in the result?

**Q4.** If the caller executes `source.add("X")` after construction, does the snapshot change?

**Q5.** If the caller executes `snapshot.items().set(0, item)`, what happens?

**Q6.** Why is `Collections.unmodifiableList(source)` insufficient to isolate a snapshot from a mutable source?

**Q7.** Is a `List<MutableNote>` created with `List.copyOf` deeply immutable?

**Q8.** To return immutable contents from mutable entities, what should you do?

**Q9.** For a nested list, does copying only the outer list keep the inner list fixed?

**Q10.** Can you pass a collection containing `null` to `List.copyOf`?

**Q11.** Can you pass an empty collection to `List.copyOf`?

**Q12.** Does `List.copyOf(new HashSet<>(...))` automatically sort alphabetically?

**Q13.** Are `List.copyOf(existingList)` and `List.of(existingList)` necessarily equivalent?

**Q14.** Why doesn't the getter of an immutable snapshot need to call `List.copyOf` again?

**Q15.** When input is already an unmodifiable list, is `List.copyOf` guaranteed to return a new reference?

**Q16.** Does `record OrderResponse(List<Item> items)` automatically defensively copy the list?

**Q17.** Why do `String` + `int` in the `Item` record help make the design safer?

**Q18.** Is it safe for Thread A to call `copyOf` on an `ArrayList` while Thread B mutates it without locking?

**Q19.** Should you write `synchronized(snapshot.items())`?

**Q20.** Is `List.copyOf` a deep copy for arbitrary object graphs?

**Q21.** How does `Stream.toList` differ from `List.copyOf` regarding null policy?

**Q22.** Which Java version introduced `Collectors.toUnmodifiableList`?

**Q23.** When you need a mutable list as a working buffer, what should you choose?

**Q24.** If the domain wants a live read-only view, is `List.copyOf` appropriate?

**Q25.** What does the demo printing `snapshotAfterEdit=A,B,A` while `sourceAfterEdit=Z,B,A,C` prove?

**Q26.** Why should all four operations—`add`, `set`, `remove`, and `clear`—be checked when testing unmodifiability?

**Q27.** What is the benefit of `withItem`?

**Q28.** Why can't you claim `List.copyOf` always has O(1) cost?

**Answers:**

1. **Java 10**, still supported in Java SE 26.
2. Accepts `Collection<? extends E>`.
3. **3**, duplicates are preserved.
4. No, the snapshot does not reflect edits made after copying.
5. Throws `UnsupportedOperationException`.
6. Because the view remains backed by `source`, so source edits show through the view.
7. No. The list holds references to mutable elements.
8. Project into immutable DTOs or defensively copy elements appropriately.
9. No. The inner list can still be mutable.
10. No, it throws `NullPointerException`.
11. Yes, producing an empty unmodifiable list.
12. No; it preserves iteration order, and `HashSet` has no stable order contract.
13. No. `List.of(existingList)` can create a single-element list containing `existingList` itself.
14. Because the field is already an unmodifiable snapshot and the elements are immutable; copying again adds no boundary protection.
15. No. The implementation may reuse an unmodifiable list.
16. No. Records are shallowly immutable; a canonical constructor is required.
17. `String` is immutable and `int` is primitive, leaving no mutable object components.
18. No atomic snapshot guarantee exists; synchronization is required.
19. No; returned lists are value-based, so avoid identity-sensitive operations.
20. No, `copyOf` is shallow regarding elements.
21. `Stream.toList` does not prohibit nulls the way `List.copyOf` does.
22. **Java 10**.
23. `new ArrayList<>(source)`.
24. No, because `List.copyOf` fixes a snapshot; use an unmodifiable view if the contract requires live updates.
25. The mutable source was edited, yet the snapshot remained independent in list structure.
26. To distinguish an unmodifiable list from a fixed-size list or a leaky view/modifier.
27. Returns a new object while preserving the old snapshot and business validation.
28. Because a mutable source generally requires iterating and copying elements; the optimization for immutable input is neither an identity nor a cost guarantee.

## 29. Summary

- **`List.copyOf` since Java 10** creates an unmodifiable list in iteration order, preserves duplicates, and rejects null sources and null elements.
- The returned snapshot does not reflect changes made to the source collection after copying.
- For an object to return a list safely, **copy at the constructor/boundary**, keep `private final List<T>`, and return the field from the getter.
- **Unmodifiable structure does not mean immutable elements.** Mutable elements and nested collections can still change; use immutable DTOs or per-level defensive copying.
- `Collections.unmodifiableList` is a **view**, not a snapshot from a mutable source.
- Repeating `List.copyOf` in every getter is unnecessary once the field holds a snapshot and elements are immutable.
- `List.of`, `Stream.toList`, and `Collectors.toUnmodifiableList` have distinct use cases, versions, and null policies; choose by contract.
- Under concurrency, protect the source while copying and safely publish snapshots.
- `List.copyOf` results have **value-based identity**; do not rely on `==`, locks, or implementation class.
- Updating an immutable object works by **creating a new version** or using a mutable aggregate with controlled business methods.
- The Java 17+ demo was compiled, executed, and verified for stdout across input aliasing, unmodifiable operations, shallow elements, nested lists, nulls, ordering, duplicates, and versioning.

## 30. Official Current References

1. [Oracle Java SE 26 — List.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): definition, null rejection, iteration order, independence from subsequent source edits, behavior when source is unmodifiable; `Since: 10`.
2. [Oracle Java SE 26 — Unmodifiable Lists](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#unmodifiable-lists): unmodifiability, null policy, value-based instances, element mutability caveat.
3. [Oracle Java SE 26 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html): differences between mutable collections, `copyOf`, and unmodifiable views.
4. [Oracle Java SE 26 — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): unmodifiable view reflecting backing-list edits.
5. [Oracle Java SE 26 — Collection](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html): Collections Framework contract and input to `copyOf`.
6. [Oracle Java SE 26 — Record](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html): **shallowly immutable** records, canonical constructors for validation and defensive copying.
7. [Oracle Java SE 26 — Stream.toList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable result, encounter order, `Since: 16`.
8. [Oracle Java SE 26 — Collectors.toUnmodifiableList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): unmodifiable, no nulls, `Since: 10`.
9. [Oracle Java SE 26 — ArrayList](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html): modifiable array-backed `List` for mutable workspaces.
10. [Java SE 26 — Collections Framework Overview](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/doc-files/coll-overview.html): distinguishing unmodifiable, immutable, and fixed-size collections.

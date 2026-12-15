# Returning Read-Only Collections from APIs — Safe Data Design with Java 10+

## 1. The Problem: Protecting Internal State While Still Letting Callers Read Data

A service often stores data in a mutable `List`, `Set`, or `Map` to support business operations. If an API method returns **the internally stored collection directly**, external code can modify the state without going through the service's rules:

```java
class UnsafeCatalog {
    private final java.util.List<String> names =
            new java.util.ArrayList<>();

    public java.util.List<String> names() {
        return names; // Exposes the internal mutable collection.
    }
}
```

A caller can invoke `catalog.names().clear()` or `add(...)` and mutate the data the service manages. Declaring the field `private final` **does not solve the problem**: `private` only restricts direct access to the field; `final` only forbids reassigning the field reference. The `ArrayList` object remains mutable, and its reference has leaked through the method.

The goal of an **API returning a read-only collection** is to ensure callers can view, search, and iterate over data, while being **unable to change the returned collection's structure through that collection API**. Since Java 10, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` allow creating *unmodifiable* snapshots with clear syntax.

This lesson answers:

- When should you return `List.copyOf`, `Set.copyOf`, or `Map.copyOf`?
- What is the difference between an **unmodifiable snapshot** and an **unmodifiable view**?
- Why can an “unmodifiable” collection still contain mutable objects?
- How do you build safe APIs with DTOs/records and defensive copies?
- How should constraints around `null`, duplicates, ordering, performance, and concurrency be documented?
- How do you test the **API contract** without depending on internal implementation classes?

All core rules about `copyOf` remain **applicable in modern Java**. The full program below uses Java 17 to illustrate `record`; the `copyOf` methods themselves have existed since **Java 10**.

## 2. Distinguishing “Return Type” from “Mutability”

The signature:

```java
public java.util.List<ProductView> products()
```

does not by itself tell callers whether they can call `add` or `set`. `List<E>` is an interface containing both read methods and *optional mutators*. Java allows a `List` implementation to reject mutating methods with `UnsupportedOperationException`.

Conversely, merely declaring the type `List` or `Collection`, or using `final`, **does not make an object immutable**:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add("Ada"); // Valid.

final java.util.List<String> reference = names;
reference.add("Grace"); // Still valid: final does not lock the object.
```

To give an API a read-only contract, **return an object whose mutators are genuinely unsupported** and clarify where the source or elements may still change.

Terms to remember:

| Term | Meaning | Automatically guaranteed by `copyOf`? |
| --- | --- | --- |
| **Unmodifiable collection** | Disallows modification through collection mutators | Yes |
| **Structural snapshot** | Later additions/removals/reference replacements in the source are not reflected in the result | Yes, with ordinary mutable sources |
| **Unmodifiable view** | Caller cannot modify through the view, yet still sees changes in the backing collection | Not `copyOf` behavior; that is `Collections.unmodifiable*` wrappers |
| **Shallow copy** | Copies element references, does not deep-clone objects | Yes, this is a limitation to know |
| **Deep immutable graph** | No observable state of any child object can be mutated | No; requires additional design |

Therefore, do not equate a **read-only reference**, an **unmodifiable collection**, and **data immutable at every level**.

## 3. Standard Approach Since Java 10: `List.copyOf`, `Set.copyOf`, `Map.copyOf`

With mutable internal state:

```java
private final java.util.List<ProductView> products =
        new java.util.ArrayList<>();

private final java.util.Set<String> categories =
        new java.util.HashSet<>();

private final java.util.Map<Long, ProductView> indexed =
        new java.util.HashMap<>();
```

The API can return:

```java
public java.util.List<ProductView> products() {
    return java.util.List.copyOf(products);
}

public java.util.Set<String> categories() {
    return java.util.Set.copyOf(categories);
}

public java.util.Map<Long, ProductView> productsById() {
    return java.util.Map.copyOf(indexed);
}
```

These two snippets are **members to be placed inside a class defining `ProductView`**, not a standalone program; a complete runnable file appears in section 12.

### Key Contracts

- **`List.copyOf(Collection)`:** creates an unmodifiable list preserving elements in the source's iteration order. The list retains repeated elements; it does not deduplicate or sort automatically.
- **`Set.copyOf(Collection)`:** creates an unmodifiable set, removing duplicate elements according to equality. It does not guarantee iteration order and does not guarantee keeping the “first” copy if distinct objects are equal via `equals()`.
- **`Map.copyOf(Map)`:** creates an unmodifiable map with the source's key–value pairs. It does not guarantee iteration order and does not deep-copy keys/values.

All three require **a non-`null` source containing no `null` elements, keys, or values**. Invalid cases throw `NullPointerException`.

All actual mutators on the result (e.g. `add`, `clear`, `set`, `put`, `remove`, `replace`, `compute`) are unsupported. Only use read operations such as `get`, `contains`, `size`, iteration, and `stream`.

### Calling with a Small Set of Fixed Values

When the elements are known at compile time, you can use `List.of(...)`, `Set.of(...)`, and `Map.of(...)`, introduced in Java 9. They create unmodifiable collections directly:

```java
var levels = java.util.List.of("BEGINNER", "ADVANCED");
var enabled = java.util.Set.of("web", "api");
var limits = java.util.Map.of("free", 10, "pro", 100);
```

Difference: `Set.of("A", "A")` throws `IllegalArgumentException` because two equal elements were passed, whereas `Set.copyOf(List.of("A", "A"))` produces a set with a single element. Similarly, `Map.of` rejects duplicate keys, while the source of `Map.copyOf` is already a `Map`, which cannot have two equivalent keys simultaneously under the Map contract.

## 4. Snapshot: Callers Cannot Modify the Result and Do Not See Later Structural Source Changes

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("A", "B"));
var snapshot = java.util.List.copyOf(source);

source.add("C");

System.out.println(source);   // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`snapshot` holds the two elements fixed at copy time. Calling `source.add(...)` afterward does not add elements to `snapshot`. This fits when a method should represent **the state at the time of the call**, rather than a continuously updating window.

Similarly for a map:

```java
var source = new java.util.HashMap<String, Integer>();
source.put("A", 1);

var snapshot = java.util.Map.copyOf(source);
source.put("B", 2);

System.out.println(snapshot.size());       // 1
System.out.println(snapshot.containsKey("B")); // false
```

Both the list and map here **prevent callers from overwriting** and **do not pick up subsequent structural changes from the source**.

**Subtlety:** the `copyOf` APIs may **reuse the instance** when the input is already a suitable unmodifiable collection. Do not conclude that “`copyOf` always allocates a new object” or use `source == snapshot` to verify protection. What you can rely on is the **behavioral contract**, not object identity.

A caller wanting fresh data must **call the API again** or use an update mechanism defined by the service. An old snapshot is not a live feed.

## 5. Unmodifiable View vs. Snapshot: Choose Correctly in API Design

Before Java 10—and still useful in the right contexts—Java provided wrappers like `Collections.unmodifiableList(source)`. However, this wrapper **is a view over the original list**:

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("A"));

var view = java.util.Collections.unmodifiableList(source);
var snapshot = java.util.List.copyOf(source);

source.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

- A caller invoking `view.add("C")` will hit `UnsupportedOperationException`.
- However, the owner of the source can still call `source.add("B")`, and `view` **sees** that change.
- `snapshot` from `List.copyOf` does not undergo that structural change.

For `Set` and `Map`, there are also `Collections.unmodifiableSet(source)` and `Collections.unmodifiableMap(source)` following the same view principle.

Do not assume an unmodifiable wrapper **makes a copy by itself**; if the goal is isolation from source changes, use `List.copyOf`/`Set.copyOf`/`Map.copyOf`, or combine a mutable copy + wrapper when `null` requirements differ.

### When Is a View Useful?

If the API specification truly is **“a read-only window that always reflects the current state of the source”**, a view can be appropriate. But you must control:

- Who owns the mutable backing collection reference.
- Synchronization mechanisms when multiple threads read and write.
- The fact that iterating the view while the backing collection changes can cause errors or inconsistent results.
- The lifetime of the view relative to the source.

Do not use a view just because the syntax looks short. If an API advertises a snapshot yet returns a live view, users may observe unexpected data changes.

## 6. Protecting API Boundaries: Defend Both Input and Output

Handling only the getter is sometimes not enough. For example, a service stores directly the list a caller passes into its constructor:

```java
final class UnsafeSettings {
    private final java.util.List<String> options;

    UnsafeSettings(java.util.List<String> options) {
        this.options = options; // Keeps the mutable reference from the caller.
    }

    java.util.List<String> options() {
        return java.util.List.copyOf(options);
    }
}
```

The getter returns a snapshot, yet the original caller can still modify `options` via the list passed to the constructor. If the service expects configuration not to change after creation, storing the raw input reference is an **aliasing bug**.

A defensive design:

```java
final class SafeSettings {
    private final java.util.List<String> options;

    SafeSettings(java.util.List<String> options) {
        this.options = java.util.List.copyOf(options);
    }

    java.util.List<String> options() {
        return options; // Already an unmodifiable snapshot from the constructor.
    }
}
```

Here the service:

1. Copies on **input** to detach from subsequent modifications to the caller's list.
2. Stores the unmodifiable collection in a private field.
3. Can return the field directly when the elements (here `String`) are immutable and the state never needs to change.

If the service must manage mutable state over time, keeping an internal mutable list and **copying upon publication** is appropriate. Do not create a fixed snapshot and expect it to update automatically.

## 7. Shallow Copy: A Read-Only Collection Does Not Freeze Element Objects

This is the most important boundary when publishing collections of *domain objects*.

Suppose:

```java
final class MutableProduct {
    String name;
    MutableProduct(String name) { this.name = name; }
}

var product = new MutableProduct("Draft");
var published = java.util.List.copyOf(
        java.util.List.of(product));

product.name = "Approved";
System.out.println(published.get(0).name); // Approved
```

Only **the element reference at index 0** is held in the snapshot. The `MutableProduct` object is still that same mutable object; the caller or another source can modify it.

Distinguish:

- `published.set(0, anotherProduct)`: **disallowed**, because it attempts to replace an element in the list.
- `published.get(0).name = "Changed"`: **possible** if the field is accessible and mutable, because it modifies **the object inside**.
- `List.copyOf` does not automatically invoke `clone()`, a copy constructor, or object serialization to make a deep copy.

The same applies to `Map.copyOf`: mutable values can change state, and mutable keys whose `equals()/hashCode()` depend on changing fields can make lookups inconsistent. The `Map` contract does not guarantee valid behavior if a key is mutated in a way that affects `equals()` comparisons while it resides in the map.

Therefore, **“returning an unmodifiable collection” is not enough to promise “deeply immutable data”**. If callers must not modify business data, use immutable elements/read-only DTOs or make defensive copies of them.

## 8. Immutable DTOs and `record`: Protect Collection Components Too

Since Java 16, `record` is a suitable tool for describing returned data. Example on Java 17:

```java
record ProductView(long id, String name, java.util.List<String> labels) {
    ProductView {
        java.util.Objects.requireNonNull(name);
        labels = java.util.List.copyOf(labels);
    }
}
```

The key point is not just `record`:

- `id` is primitive, `name` is immutable `String`.
- `labels` has type `List<String>` and is **defensively copied** in the compact constructor.
- Even if a caller passes an `ArrayList` and edits it later, `ProductView.labels()` does not change along with the source list.
- Since label elements are immutable `String`s, no deeply nested mutable state remains in this example.

Example:

```java
var external = new java.util.ArrayList<>(
        java.util.List.of("java", "api"));

var product = new ProductView(1L, "Guide", external);
external.add("hijacked");

System.out.println(product.labels()); // [java, api]
```

Without `labels = List.copyOf(labels);`, a `record` **does not automatically deep-copy** the list, because a record only fixes the reference to that component. Defense must be designed to the depth appropriate for the actual element types.

Java 10 lacks `record` syntax; you can use a `final class` with `private final` fields, constructor input validation, and defensive copying. That remains a valid design in Java 17/21/25, not an obsolete mechanism.

## 9. Choosing Between Returning List, Set, and Map

Each collection type expresses a different **data contract**, independent of whether it is modifiable:

| Return Type | Use When | What Callers Can Rely On | Caution |
| --- | --- | --- | --- |
| `List<T>` | Order matters and duplicate elements may be kept | Order fixed in the list, indexed access | `List.copyOf` does not accept null elements |
| `Set<T>` | Element uniqueness is required | No two equal elements per the Set contract | `Set.copyOf` does not promise iteration order |
| `Map<K,V>` | Mapping from keys to values is needed | Lookup by key and key–value association | Keys must have stable identity/`equals()/hashCode()` |

### List: Order Matters

If an API returns chronological event history, `List.copyOf(events)` is suitable once the service has placed events in the right order. `List.copyOf` **does not sort automatically**. Ordering rules must be decided before publishing.

### Set: No Implicit Ordering

`Set.copyOf(List.of("B", "A", "B"))` yields a two-element set, but does not guarantee iteration will always be `A` then `B`. If the API needs a stable display order, return a **sorted List** or expose an appropriate ordered abstraction; do not switch to `Set` solely to “deduplicate” and lose ordering requirements.

If distinct objects are considered equal, `Set.copyOf` may keep an arbitrary representative. When which representative is retained has business meaning, resolve that selection before building the set.

### Map: Requires Stable Keys

Do not use an entire mutable entity as a key if `equals()/hashCode()` relies on mutable state. Prefer `String` keys or immutable value objects; if values are mutable, consider creating separate immutable DTOs/values when publishing.

Do not rely on `Map.copyOf` preserving the iteration order of a `LinkedHashMap`. If order must be part of the contract, you can return a **sorted List of entry DTOs** or an explicitly ordered and defended abstraction.

## 10. Nulls, Duplicates, and Exceptions: Do Not Change APIs Without Checking Contracts

### Nulls in `copyOf`

`List.copyOf` and `Set.copyOf` reject `null` elements; `Map.copyOf` rejects `null` keys or values. A `null` source is also invalid:

```java
var input = new java.util.ArrayList<String>();
input.add(null);

// var result = java.util.List.copyOf(input);
// Throws NullPointerException at runtime.
```

When a service previously returned a list containing `null` as a sentinel, switching directly to `List.copyOf` changes not only mutability but also **the data policy**. Decide explicitly: validate and fail, filter (if business logic permits), or represent absence with a suitable type.

Do not silently strip out nulls just because “`copyOf` dislikes null” if null was part of an existing contract.

### Duplicates

- `List.copyOf` permits duplicate elements, preserving count and order from the source.
- `Set.copyOf` removes equal elements; if instances are equal via `equals()` yet carry different metadata, there is no guarantee which instance is chosen.
- `Set.of("A","A")` throws `IllegalArgumentException`, unlike `Set.copyOf(List.of("A","A"))`.
- `Map.of(k1, v1, k2, v2)` rejects duplicate keys; `Map.copyOf` accepts a `Map` that already enforces key uniqueness.

Before refactoring an API, write tests for duplicates, nulls, and ordering so you do not accidentally change data semantics.

### Errors When Modifying Results

Calls such as:

```java
var safe = java.util.List.copyOf(java.util.List.of("A", "B"));

// safe.add("C"); // UnsupportedOperationException
// safe.set(0, "X"); // UnsupportedOperationException
// safe.sort(java.util.Comparator.naturalOrder()); // Cannot sort in-place
```

are invalid mutations on an unmodifiable object. Do not “catch the exception and continue” as a routine data-handling flow; instead, if the caller needs to edit **their own copy**, intentionally create a mutable copy.

## 11. Build and Transform Pipelines Before Publishing

### Mutable Builder → Read-Only Snapshot

```java
var working = new java.util.ArrayList<String>();
working.add("B");
working.add("A");
working.sort(java.util.Comparator.naturalOrder());

java.util.List<String> published = java.util.List.copyOf(working);
System.out.println(published); // [A, B]
```

Do not call `published.sort(...)`; sort **before** copying, or build a new result collection.

### Read-Only Snapshot → Private Mutable Copy When Needed

```java
var received = java.util.List.copyOf(
        java.util.List.of("A", "B"));

var editable = new java.util.ArrayList<>(received);
editable.add("C");

System.out.println(received); // [A, B]
System.out.println(editable); // [A, B, C]
```

If an API returns an unmodifiable `List<T>`, the caller still has full freedom to create a mutable copy for local work. What the API needs to prevent is **directly modifying state managed by the service**.

### Streams and Collectors: Understand the Exact Contracts

Since Java 10:

```java
var published = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableList());

var publishedSet = java.util.stream.Stream.of("A", "B", "A")
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

Both collectors reject nulls and produce unmodifiable results. Conversely, `Collectors.toList()`/`toSet()` **make no guarantee** about the implementation type or mutability of the returned collection, so you should not rely on them either to publish an unmodifiable API or to guarantee a mutable one.

Since Java 16, `Stream.toList()` also produces an unmodifiable list:

```java
var list = java.util.stream.Stream.of("A", "B").toList();
// list.add("C"); // UnsupportedOperationException
```

`Stream.toList()` is not the same method as `Collectors.toList()`; when refactoring, read the contract of the exact API used.

If a caller needs a specific mutable list:

```java
var editable = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));

editable.add("C");
```

Best practice is to **pick a collection for an explicit purpose**, rather than using a collector with a vague contract and casting at runtime.

## 12. Complete Java 17+ Example: Snapshot API, Safe DTO, and Difference from a View

Create the file **`ReadOnlyCollectionApiDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class ReadOnlyCollectionApiDemo {
    record ProductView(long id, String name, List<String> labels) {
        ProductView {
            Objects.requireNonNull(name);
            labels = List.copyOf(labels);
        }
    }

    static final class CatalogApi {
        private final List<ProductView> products = new ArrayList<>();
        private final Set<String> labels = new HashSet<>();
        private final Map<Long, ProductView> byId = new HashMap<>();

        void add(ProductView view) {
            Objects.requireNonNull(view);
            if (byId.containsKey(view.id())) {
                throw new IllegalArgumentException("Duplicate id");
            }
            products.add(view);
            labels.addAll(view.labels());
            byId.put(view.id(), view);
        }

        List<ProductView> products() { return List.copyOf(products); }
        Set<String> labels() { return Set.copyOf(labels); }
        Map<Long, ProductView> byId() { return Map.copyOf(byId); }
    }

    static void showMutation(String operation, Runnable attempt) {
        try {
            attempt.run();
            System.out.println(operation + ": unexpectedly succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println(operation + ": UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        var catalog = new CatalogApi();
        var inputLabels = new ArrayList<>(List.of("java", "api"));
        var first = new ProductView(101L, "Guide", inputLabels);
        inputLabels.add("edited outside");
        System.out.println("record labels=" + first.labels());

        catalog.add(first);
        var listSnapshot = catalog.products();
        var setSnapshot = catalog.labels();
        var mapSnapshot = catalog.byId();

        showMutation("list.add", () ->
                listSnapshot.add(new ProductView(999L, "Other", List.of())));
        showMutation("set.clear", setSnapshot::clear);
        showMutation("map.put", () -> mapSnapshot.put(999L, first));

        catalog.add(new ProductView(102L, "Reference", List.of("java", "docs")));
        System.out.println("old list size=" + listSnapshot.size());
        System.out.println("current list size=" + catalog.products().size());
        System.out.println("old map contains 102=" + mapSnapshot.containsKey(102L));
        System.out.println("current map contains 102=" + catalog.byId().containsKey(102L));
        System.out.println("old labels=" + new TreeSet<>(setSnapshot));
        System.out.println("current labels=" + new TreeSet<>(catalog.labels()));

        var working = new ArrayList<>(List.of("A"));
        var readonlyView = Collections.unmodifiableList(working);
        var detachedCopy = List.copyOf(working);
        working.add("B");
        System.out.println("view after source edit=" + readonlyView);
        System.out.println("copy after source edit=" + detachedCopy);

        var mutableCopy = new ArrayList<>(listSnapshot);
        mutableCopy.add(new ProductView(103L, "Workbook", List.of()));
        System.out.println("editable copy size=" + mutableCopy.size());
        System.out.println("original snapshot size=" + listSnapshot.size());

        var nullable = new ArrayList<String>();
        nullable.add(null);
        try {
            List.copyOf(nullable);
        } catch (NullPointerException expected) {
            System.out.println("null element: NullPointerException");
        }
    }
}
```

Use JDK 17+:

```bash
javac --release 17 ReadOnlyCollectionApiDemo.java
java ReadOnlyCollectionApiDemo
```

**Exact stdout**, compiled and run:

```text
record labels=[java, api]
list.add: UnsupportedOperationException
set.clear: UnsupportedOperationException
map.put: UnsupportedOperationException
old list size=1
current list size=2
old map contains 102=false
current map contains 102=true
old labels=[api, java]
current labels=[api, docs, java]
view after source edit=[A, B]
copy after source edit=[A]
editable copy size=2
original snapshot size=1
null element: NullPointerException
```

Explanation:

1. `ProductView` is a record whose `List<String> labels` is defensively copied; modifying `inputLabels` after creating the record **does not change** `first.labels()`.
2. The three getters `products()`, `labels()`, and `byId()` use `List.copyOf`, `Set.copyOf`, and `Map.copyOf` respectively, so mutations through the snapshots are rejected.
3. `listSnapshot` and `mapSnapshot` obtained before the service added product 102 do not see the new product. Calling the getters again reflects the new state.
4. In the demo, `TreeSet` is used **only to print the label set in deterministic order**. Do not infer that `Set.copyOf` itself guarantees ordering.
5. `Collections.unmodifiableList(working)` reflects adding element `B` to `working`, whereas `List.copyOf(working)` created earlier retains the snapshot `[A]`.
6. `new ArrayList<>(listSnapshot)` produces a private mutable copy; adding an element to it does not alter the old snapshot.
7. `List.copyOf` rejects null elements with `NullPointerException`.

`CatalogApi` in the demo **is not designed for unsynchronized concurrent writes/reads**. The demo illustrates unmodifiable boundaries, not a complete concurrency solution.

The program uses `record`, so it compiles with Java 17; for a Java 10 project, you can replace `ProductView` with an immutable `final class`, keeping the same `List.copyOf/Set.copyOf/Map.copyOf` logic.

## 13. Thread-Safety and Snapshot Consistency

An error-prone assumption: “Simply calling `List.copyOf` is thread-safe.” In reality:

- An unmodifiable snapshot has no mutators that alter the structure of **the snapshot itself**.
- However, **creating a snapshot from a source collection being modified concurrently** must be made safe through locking, ownership, copy-on-write, or an appropriate immutable data model. `ArrayList`/`HashMap` do not become thread-safe simply because a getter calls `copyOf`.
- If elements are mutable objects shared across threads, `copyOf` does not automatically ensure thread safety for each element's internal state.
- If a service updates multiple related collections (product List, label Set, index Map), calling three getters at three instants **does not automatically produce an atomic snapshot across all three**. To keep data consistent across multiple collections, design a composite snapshot at an explicit synchronization point.

One design direction for read-mostly state: build an **immutable state object** holding the snapshots, then publish that entire object through a thread-safe mechanism such as a `volatile` reference or `AtomicReference<State>`. This lets fields within the state be observed consistently per version. Synchronization requirements when building the new state still need to be verified separately.

Do not conclude that “returning a read-only collection” automatically resolves all race conditions.

## 14. Performance and Choosing When to Create Copies

Creating a snapshot from a large mutable collection can take time and space proportional to the number of elements. If an API is called repeatedly on a hot path, copying the entire list on every read can create CPU, allocation, or GC pressure.

However, **do not optimize by exposing mutable state**. Options depending on read/write frequency:

- **Build once:** use `List.copyOf`/`Set.copyOf`/`Map.copyOf` in the constructor and return the unmodifiable field.
- **Write rarely, read often:** update a new immutable snapshot on each business change, then reuse that snapshot across many reads.
- **Write often, read rarely:** keep internal mutable structures and create snapshots on read or at data handoff points.
- **Need streaming/paging over large data:** consider pagination APIs or lifecycle-managed iterators/streams; do not pass the entire state just to read a few elements.

Do not assume every `copyOf` call allocates a new object. Some unmodifiable inputs may be reused per the API contract. At the same time, do not rely on the JDK performing that optimization; benchmark against your actual workload when needed.

APIs with element-level immutable data are generally easier to cache and share, though concurrency boundaries still need to be designed if overall state changes.

## 15. Designing API Signatures for Clear Contracts

An API can declare:

```java
public java.util.List<ProductView> products();
```

Benefit: callers depend on **the `List` abstraction**, not `ArrayList`, `ImmutableCollections`, or internal JDK classes. However, **the signature alone cannot express unmodifiability in Java's regular type system**. Document it in the Javadoc/API contract:

> Returns an unmodifiable snapshot of the product list at the time of the call. The list preserves the order published by the service; callers must not attempt to modify it directly. `ProductView` elements are designed with immutable state.

This is an example contract description to adapt to the real system. If the API intentionally returns a live view, state clearly “view reflecting source changes” rather than calling it a snapshot. If the data is only read-only at the collection level while elements remain mutable, **that limitation must be documented**.

Practical point: do not use `List.copyOf` and return an internal implementation type, such as a JDK-specific class name. Keep appropriate abstractions and test behavior.

### Avoiding Mutable Reference Leaks Through Side Paths

If a class has a `List.copyOf(products)` getter while another method returns `products` directly, or returns a mutable element object whose state callers can change, the protection boundary is still breached. Audit aliasing paths:

- Constructors and setters accepting input collections.
- Getters returning collections or subLists.
- Iterators/streams opened directly over mutable state.
- Element getters returning objects with mutable fields.
- APIs returning Maps whose keys/values are themselves mutable domain objects.

Protect the system along **the entire data path**, not just one nice-looking getter.

## 16. Common Mistakes and Fixes

**Mistake 1: Returning `private final ArrayList` directly.** `final` does not stop callers from mutating the object through the returned reference. Use `List.copyOf` when a snapshot is needed.

**Mistake 2: Using `Collections.unmodifiableList(internal)` and calling it a snapshot.** That is a view that can reflect source updates; use `List.copyOf(internal)` if you want to isolate structural changes.

**Mistake 3: Assuming `List.copyOf` makes a deep copy.** Mutable element objects can still change. Return immutable DTOs/value objects or defensively copy at the element level.

**Mistake 4: Using `Set.copyOf` and testing iteration order.** The resulting set promises no order; if order matters, choose a sorted List or an API with an explicit ordering contract.

**Mistake 5: Passing a nullable collection to `copyOf` without checking.** Null is rejected; an explicit handling policy is needed.

**Mistake 6: Using `Collectors.toList()` to promise unmodifiability.** This collector promises neither mutability nor unmodifiability. Choose `toUnmodifiableList()`/`Stream.toList()`/`List.copyOf(...)` as required.

**Mistake 7: Thinking `Stream.toList()` creates a mutable `ArrayList`.** Since Java 16, the result is unmodifiable. If modification is needed, copy into an `ArrayList` or use `toCollection(ArrayList::new)`.

**Mistake 8: Using mutable keys in `Map.copyOf`.** Changing `equals()/hashCode()` of a key already in the map leaves map behavior unspecified. Use immutable key IDs.

**Mistake 9: Using a `record` holding a mutable `ArrayList` without copying.** Records do not deep-freeze objects. Collection components and nested objects must be defensively copied.

**Mistake 10: Believing unmodifiable equals thread-safe.** Snapshots do not solve concurrent writes to the source or shared mutable elements.

**Mistake 11: Trying to modify the object and catching the exception as “normal business flow.”** If data transformation is needed, perform it on a mutable builder/copy, then publish a new snapshot.

**Mistake 12: Relying on identity/implementation of the `copyOf` result.** Do not depend on `==`, `getClass().getName()`, or whether the JDK creates a physical copy.

## 17. Code Review Checklist

- [ ] Confirmed whether the API returns a **snapshot** or a **live view**; Javadoc and implementation match.
- [ ] No unintended path returning an internal mutable reference.
- [ ] Not confusing a `private final` field with an unmodifiable collection.
- [ ] Chose the right `List`/`Set`/`Map` for ordering, uniqueness, and lookup requirements.
- [ ] Source and elements/keys/values handle `null` policies compatible with `copyOf`.
- [ ] If a `Set` receives elements equal under `equals()`, is keeping an arbitrary representative acceptable for the business logic?
- [ ] `Map` keys have stable `equals()/hashCode()` throughout the map's lifetime.
- [ ] Are elements/DTOs genuinely immutable at the required protection level, including nested collections in records?
- [ ] If the returned collection contains mutable objects, the shallow-copy limitation is clearly documented.
- [ ] Considered concurrency during snapshot creation and when publishing state across multiple fields.
- [ ] If data is large or getters are called frequently, considered copy frequency and snapshot caching?
- [ ] Tests verify API behavior without depending on implementation class names or unguaranteed ordering.
- [ ] Callers needing to edit their own copy have a clear `new ArrayList<>(...)`/`new HashMap<>(...)`/`new HashSet<>(...)` path.

## 18. Self-Check Questions

**1.** Why is `private final List<X> data` not enough to ensure callers cannot modify it?

**Answer:** `final` only prevents reassigning the reference variable/field. If a getter returns the internal `ArrayList` object, callers can still call `add/remove/set` on that object.

**2.** What is the difference between `List.copyOf(source)` and `Collections.unmodifiableList(source)`?

**Answer:** `copyOf` creates an unmodifiable structural snapshot that does not reflect subsequent additions/removals in the mutable source. `unmodifiableList` creates a read-only view that still sees changes made to the backing list elsewhere.

**3.** Does `List.copyOf` turn each mutable `ProductView` into an immutable object?

**Answer:** No. It is a shallow copy; element objects can still be modified through other references.

**4.** If an API needs an ordered list that may contain repeated elements, is `Set.copyOf` suitable?

**Answer:** No. `Set` deduplicates and promises no iteration order. Keep a `List`, sorting it before publishing if needed.

**5.** Why can `record Product(List<String> labels)` still be changed indirectly?

**Answer:** The component is a reference to the list; the caller still holds the mutable list and can modify it. In the constructor, use `labels = List.copyOf(labels);` to defend the structure (and ensure elements are also immutable if deep immutability is required).

**6.** Why should you not write `return Collections.unmodifiableList(internalList);` when the API advertises a snapshot?

**Answer:** Callers can see data change later when the service modifies `internalList`; that is a live view, not an isolated snapshot.

**7.** Is `Map.copyOf` suitable when keys are mutable objects whose hash code depends on a frequently changing `status`?

**Answer:** Not safe. `copyOf` does not protect keys; immutable keys are required, typically a separate unchanging ID.

**8.** What does `List.copyOf` do when given a `List` containing a `null` element?

**Answer:** Throws `NullPointerException`; the null policy must be handled before copying.

**9.** Why is `Set.of("A","A")` different from `Set.copyOf(List.of("A","A"))`?

**Answer:** `Set.of` rejects duplicate elements with `IllegalArgumentException`, whereas `Set.copyOf` deduplicates according to the Set contract.

**10.** If you need to modify a list returned from an API without changing the original snapshot, what should you do?

**Answer:** Create `new ArrayList<>(returnedList)`, edit the new mutable copy, and optionally call `List.copyOf` again if the final result should be unmodifiable.

**11.** Does an API returning `List.copyOf(state)` automatically guarantee safety when another thread is adding/removing from `state` during copying?

**Answer:** No. Synchronization/ownership or an appropriate immutable state-publishing architecture must be ensured.

**12.** To have an API return fully immutable, easily cacheable data, what must be considered besides `copyOf`?

**Answer:** Design elements and objects nested inside elements with immutable state, defend both input and output, ensure stable keys, and pair with an appropriate state publication/update mechanism.

## Current Official Java Documentation

- [Java SE 25 — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable snapshot, preserves source iteration order, rejects null.
- [Java SE 25 — `Set.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): unmodifiable set, duplicate element handling, does not guarantee iteration order.
- [Java SE 25 — `Map.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable map copy and limitations with mutable keys/values.
- [Java SE 25 — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): live view wrapper over a backing list.
- [Java SE 25 — `Collection`: Unmodifiable and View Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): distinguishing modifiability from element immutability.
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): guidance on choosing snapshots vs. views and properties of unmodifiable collections.
- [Java SE 25 — `Collectors.toUnmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): collector producing an unmodifiable list since Java 10.
- [Java SE 25 — `Stream.toList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable list since Java 16.
- [OpenJDK — JEP 395: Records](https://openjdk.org/jeps/395): record syntax standardized since Java 16; does not automatically provide deep immutability.

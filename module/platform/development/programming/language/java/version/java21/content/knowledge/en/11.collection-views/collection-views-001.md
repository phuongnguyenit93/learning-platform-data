# Distinguishing Views, Copies, Snapshots, and Unmodifiable Collections

When an API accepts or returns a collection, it is important to specify clearly how data is shared. A `List` returned from `subList()` can be a view backed by the original list; `new ArrayList<>(source)` creates a separate list structure; `List.copyOf(source)` creates an unmodifiable list; while `Collections.unmodifiableList(source)` only blocks modification operations through the wrapper while still observing changes from the original list.

These objects may all implement `List`, yet they have different lifecycles, mutability, and relationships to the source data. Confusing them easily causes bugs when data is modified unexpectedly, when collections are returned across module boundaries, or when a stable state needs to be saved for later processing.

## Learning Objectives

After this lesson, you can:

- Distinguish a collection view from a copy with an independent structure.
- Explain what a snapshot is and why an ordinary copy is only a shallow copy.
- Distinguish an unmodifiable view from an unmodifiable collection created via factory methods or `copyOf`.
- Choose the right APIs such as `subList`, `Collections.unmodifiableList`, `List.copyOf`, and copy constructors.
- Recognize the impact of source mutations, element mutations, and concurrent access.
- Design safe APIs that return collections with clear contracts.

## 1. Four Concepts to Distinguish

### 1.1. View

A view is an object that provides a perspective or set of operations over data managed by another object. A view typically does not own an independent copy of the elements. Changes on the source can appear in the view; if the view allows modifications, changes made through the view can be written back to the source.

Common examples:

- `List.subList(from, to)` returns a view of a range of a list.
- `Map.keySet()`, `Map.values()`, and `Map.entrySet()` return views backed by the map.
- `Collections.unmodifiableList(list)` returns a wrapper that prevents modification through the wrapper, while still reading from the original list.
- `SequencedCollection.reversed()` returns a view with an encounter order reversed relative to the original collection.

Not every view allows modification. Modifiability depends on the contract of the view and the backing collection.

### 1.2. Copy

A copy has its own structure created by taking the elements from the source collection and placing them into another collection. Adding or removing elements in one collection does not automatically change the structure of the other collection.

Example:

```java
List<String> source = new ArrayList<>(List.of("a", "b"));
List<String> copy = new ArrayList<>(source);

copy.add("c");
System.out.println(source); // [a, b]
System.out.println(copy);   // [a, b, c]
```

A copy constructor creates a new collection, but does not necessarily deep-copy the element objects. With `List<Customer>`, both lists can contain the same `Customer` references.

### 1.3. Snapshot

A snapshot is a record of a collection's state at a specific point in time or within a defined time window. In Java code, a snapshot is usually created by copying elements into a separate collection. A snapshot has a structure independent of the source, so subsequent additions or removals on the source do not alter the snapshot's structure.

Snapshot is not a special interface or keyword of the Java Collections Framework. It is a term describing the purpose and contract of captured data. A snapshot can be mutable or unmodifiable; that depends on how it is created.

### 1.4. Unmodifiable Collection

An unmodifiable collection is a collection where operations that alter its structure or contents through the collection API are not supported. Mutator methods typically throw `UnsupportedOperationException`.

Java provides several ways to create unmodifiable collections, such as:

- `List.of(...)`, `Set.of(...)`, `Map.of(...)`.
- `List.copyOf(...)`, `Set.copyOf(...)`, `Map.copyOf(...)`.
- The wrappers `Collections.unmodifiableList(...)`, `unmodifiableSet(...)`, `unmodifiableMap(...)`.

These three groups do not share the same semantics regarding the data source. The `of` factories create an unmodifiable collection from the passed-in elements; `copyOf` creates an unmodifiable collection from a source collection; whereas `Collections.unmodifiable...` creates an unmodifiable view over another collection.

Unmodifiable also does not mean deep immutable. If an element is a mutable object, the element's internal state can still change through another reference.

## 2. Relationship Between Source, View, and Copy

The following diagram illustrates three common relationship types:

```mermaid
flowchart TD
    S[Source collection]
    S -->|subList / keySet / reversed| V[View modifiable depending on contract]
    S -->|Collections.unmodifiableList| U[Unmodifiable view]
    S -->|new ArrayList / List.copyOf| C[Independent collection copy]
    V <-->|Reads and supported modifications| S
    U -->|Reads current data| S
    C -.->|No longer structurally linked| S
```

| Characteristic | Modifiable view | Unmodifiable view | Copy with separate structure |
|---|---|---|---|
| Reads changes from source | Yes, per view contract | Yes | No |
| Modifies via held reference | Yes, if operation is supported | No | Depends on copy type |
| Modifies source structure via that reference | Possibly | No | No |
| Shares element references | Yes | Yes | Typically yes |
| Examples | `subList`, `keySet`, `reversed` | `Collections.unmodifiableList` | `new ArrayList`, `List.copyOf` |

An important point: both views and copies can be assigned to the same interface type such as `List<E>`. Looking solely at the declared type cannot tell whether the object shares data with a source. You must check the API that produced it and that API's contract.

## 3. List View: `subList()`

`subList(fromIndex, toIndex)` returns a view of the original list in the range from `fromIndex` (inclusive) to `toIndex` (exclusive). It does not create an independent list.

```java
List<String> tasks = new ArrayList<>(
    List.of("compile", "test", "package", "deploy")
);

List<String> verification = tasks.subList(1, 3);
System.out.println(verification); // [test, package]

verification.set(0, "integration-test");
System.out.println(tasks);
// [compile, integration-test, package, deploy]

verification.remove(1);
System.out.println(tasks);
// [compile, integration-test, deploy]
```

Supported changes through `verification` directly affect `tasks`. Changing an element at the corresponding position in the original list is also reflected in the view.

### 3.1. Rules When Modifying the Original List Outside the View

Under the `List.subList` contract, the semantics of the view become undefined if the backing list is structurally modified in any way other than through the returned view itself. Therefore, you should not keep a `subList` and arbitrarily add or remove elements on the original list while continuing to use the view.

Example to avoid:

```java
List<String> source = new ArrayList<>(List.of("a", "b", "c"));
List<String> part = source.subList(1, 3);

source.add("d");

// Do not continue relying on the state or results of part here.
```

If an independent slice of data is needed, create a copy immediately when taking the slice:

```java
List<String> snapshot = new ArrayList<>(source.subList(1, 3));
```

Then `snapshot` has its own structure and does not depend on the lifecycle of the `subList` view.

## 4. Map Views

Map provides three key views:

- `keySet()` — view of the keys.
- `values()` — view of the values.
- `entrySet()` — view of the key-value pairs.

These views are backed by the source map. If the map changes, the view contents change accordingly. Certain removal operations through a view also remove the corresponding mapping from the map.

```java
Map<String, Integer> inventory = new HashMap<>();
inventory.put("book", 4);
inventory.put("pen", 10);

Set<String> keys = inventory.keySet();
Collection<Integer> quantities = inventory.values();

inventory.put("notebook", 7);
System.out.println(keys); // Includes notebook

keys.remove("pen");
System.out.println(inventory.containsKey("pen")); // false
```

The `values()` view can contain duplicate values because different keys can map to the same value. `keySet()` and `entrySet()` have their own element rules according to the Map contract.

### 4.1. Operating Through `entrySet()`

With a mutable map like `HashMap`, entries obtained from `entrySet()` can support `setValue()` to replace the corresponding mapped value:

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    if (entry.getKey().equals("An")) {
        entry.setValue(10);
    }
}

System.out.println(scores.get("An")); // 10
```

Not every map or entry supports every modification operation. With an unmodifiable map, write operations through the map or its views are all unsupported.

## 5. Reversed Views in Sequenced Collections

Since Java 21, `SequencedCollection`, `SequencedSet`, and `SequencedMap` provide `reversed()` to obtain a view with an encounter order reversed relative to the source.

```java
List<String> steps = new ArrayList<>(List.of("start", "build", "finish"));
SequencedCollection<String> reverse = steps.reversed();

System.out.println(reverse); // [finish, build, start]

reverse.addFirst("review");
System.out.println(steps);
// [start, build, finish, review]
```

`reverse` is a view backed by `steps`, not a copy. Adding to the front of the reversed view corresponds to adding to the end of the source. If the original collection does not support modification, the reversed view does not automatically become a mutable collection.

When only reverse iteration is needed, `reversed()` avoids creating a new list solely to reverse the order. When a separate independent state needs to be saved, copy the view:

```java
List<String> reverseSnapshot = new ArrayList<>(steps.reversed());
```

## 6. Unmodifiable Views with `Collections.unmodifiable...`

Methods such as `Collections.unmodifiableList`, `unmodifiableSet`, and `unmodifiableMap` return a wrapper that blocks modification operations through that wrapper.

```java
List<String> source = new ArrayList<>(List.of("red", "green"));
List<String> readOnly = Collections.unmodifiableList(source);

source.add("blue");
System.out.println(readOnly); // [red, green, blue]

// readOnly.add("black"); // UnsupportedOperationException
```

`readOnly` is not a snapshot. It still reads from `source`, so anyone holding a reference to the source can change the contents seen by readers of the view.

The wrapper blocks modification paths through the wrapped collection API, including operations via iterators or subviews according to the wrapper's contract. However, the wrapper cannot prevent another reference from modifying the source object.

### 6.1. When to Use an Unmodifiable View?

Use an unmodifiable view when you want to grant read access via a reference while still wanting the source to reflect the latest state:

```java
public final class Team {
    private final List<String> members = new ArrayList<>();

    public List<String> members() {
        return Collections.unmodifiableList(members);
    }

    public void addMember(String name) {
        members.add(name);
    }
}
```

Callers cannot add or remove members through the returned list, yet subsequent calls to `members()` or the previously held view itself will observe members added via `Team.addMember`. This is a read-only API in terms of access rights, but the data is not a stable snapshot.

If the API needs to return an independent state at the time of the call, an unmodifiable view does not satisfy that requirement.

## 7. Mutable Copies and Modifiable Snapshots

Collection constructors typically create a new structure:

```java
List<String> source = new ArrayList<>(List.of("a", "b"));
List<String> snapshot = new ArrayList<>(source);

source.add("c");
snapshot.add("x");

System.out.println(source);   // [a, b, c]
System.out.println(snapshot); // [a, b, x]
```

Adding or removing elements in one list does not alter the structure of the other list. This snapshot remains mutable because `ArrayList` supports modification operations.

For other types, the corresponding copy constructor can be chosen:

```java
Set<String> setSnapshot = new HashSet<>(source);
Map<String, Integer> mapSnapshot = new HashMap<>(originalMap);
```

Choose the implementation according to the contract you need to preserve. `HashSet` does not guarantee encounter order; `LinkedHashSet` maintains encounter order in linked order; `TreeSet` maintains comparator order. Creating a snapshot does not automatically preserve every characteristic of the source type if the target type differs from the source type.

## 8. Unmodifiable Copies with `copyOf` and Factory Methods

Java provides factories to create unmodifiable collections:

```java
List<String> fixedList = List.of("a", "b", "c");
Set<String> fixedSet = Set.of("red", "green");
Map<String, Integer> fixedMap = Map.of("An", 8, "Binh", 9);
```

These collections do not support adding, removing, or replacing elements. The factories also reject `null`; `Set.of` and `Map.of` additionally reject duplicate elements or keys according to their contracts.

When you already have a source collection, you can create an unmodifiable copy:

```java
List<String> source = new ArrayList<>(List.of("first", "second"));
List<String> frozen = List.copyOf(source);

source.add("third");
System.out.println(source); // [first, second, third]
System.out.println(frozen); // [first, second]

// frozen.add("fourth"); // UnsupportedOperationException
```

Corresponding APIs include `Set.copyOf` and `Map.copyOf`. They create unmodifiable collections containing the elements or mappings taken from the source at creation time. `List.copyOf` preserves the source's encounter order; the iteration order of the result of `Set.copyOf` and `Map.copyOf` is not guaranteed to match the source order.

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` do not accept `null` in their respective positions: lists/sets do not accept null elements, and maps do not accept null keys or values. If the source contains null, the call throws `NullPointerException`.

### 8.1. `copyOf` Is Not a Deep Copy

The `copyOf` methods copy the collection structure and retain the element references. They do not automatically clone the internal state of each object.

```java
final class Profile {
    private String nickname;

    Profile(String nickname) {
        this.nickname = nickname;
    }

    void rename(String nickname) {
        this.nickname = nickname;
    }

    String nickname() {
        return nickname;
    }
}

List<Profile> source = new ArrayList<>();
Profile profile = new Profile("An");
source.add(profile);

List<Profile> frozen = List.copyOf(source);
profile.rename("An Nguyen");

System.out.println(frozen.getFirst().nickname()); // An Nguyen
```

Elements cannot be added or removed through `frozen`, yet the shared `Profile` object can still be modified. To obtain a deep snapshot, the application must define how to copy each element, such as creating immutable DTOs or calling an appropriate copy method on each object.

## 9. Shallow Copy, Deep Copy, and Snapshot Stability

A shallow copy copies element references into a new collection structure. A deep copy also creates independent element objects according to the domain's copying rules. The Java Collections Framework does not provide a general-purpose deep copy operation because it cannot know how to properly copy every element type.

```mermaid
flowchart TD
    A[Source collection] --> B[Shallow copy]
    A --> C[Application-defined deep copy]
    B --> D[New structure]
    D --> E[Same element references]
    C --> F[New structure]
    F --> G[Elements copied per domain rules]
```

A shallow snapshot remains structurally stable when the source adds or removes elements after the copy time. However, the state of shared elements can still change. Therefore, you must determine at what level the snapshot needs to be stable:

- Only need the element structure to remain unchanged: a shallow copy is usually sufficient.
- Also need the state of individual elements to remain unchanged: use immutable elements or an intentional deep copy.
- Need a consistent snapshot in a multithreaded environment: synchronization or a snapshot mechanism with consistency guarantees from the source data structure is required.

Do not assume that calling a copy constructor on a collection currently being updated by multiple threads will produce an atomic snapshot. The result depends on the iterator contract and synchronization mechanism of the source collection; some collections may throw `ConcurrentModificationException`, while some concurrent collections provide weakly consistent iterators. If a consistent snapshot is needed, create the copy under the same synchronization lock that all writers obey, or use an appropriate immutable/copy-on-write data model.

## 10. Choosing a Collection Type by API Requirement

| Requirement | API to consider | Relationship to source |
|---|---|---|
| Only want to view a slice of a list | `subList()` | View backed by the original list |
| Want to read keys/values/entries of a map | `keySet()`, `values()`, `entrySet()` | View backed by the map |
| Want to iterate in reverse over a collection with encounter order | `reversed()` | Reverse-ordered view |
| Want to block modifications via returned reference while still seeing new state | `Collections.unmodifiableList(...)` and corresponding wrappers | Unmodifiable view |
| Want a mutable copy of a list | `new ArrayList<>(source)` | Independent structure, shallow copy |
| Want an unmodifiable snapshot of a list | `List.copyOf(source)` | Unmodifiable copy |
| Want a fixed collection from known elements | `List.of`, `Set.of`, `Map.of` | Unmodifiable collection |

Several questions help choose the right API:

1. Does the recipient need to see the latest changes from the source?
2. Is the recipient allowed to add, remove, or replace elements?
3. Does the data need to be independent at the structural level or also at the individual element state level?
4. Is preserving encounter order required?
5. Can the source change concurrently while creating the copy?
6. Can the collection contain `null`?

Answering these questions before choosing a view or copy helps the API express data ownership and lifecycle accurately.

## 11. Designing Safe Collection-Returning APIs

Suppose a class manages granted permissions:

```java
public final class AccessPolicy {
    private final Set<String> roles = new LinkedHashSet<>();

    public void grant(String role) {
        roles.add(role);
    }

    public Set<String> rolesView() {
        return Collections.unmodifiableSet(roles);
    }

    public Set<String> rolesSnapshot() {
        return Set.copyOf(roles);
    }
}
```

The two return methods have different contracts:

- `rolesView()` returns an unmodifiable view. Callers cannot modify the set through that reference, yet they still see roles granted later.
- `rolesSnapshot()` returns an unmodifiable copy. Granting roles after the call does not change the returned set.

In this example, `Set.copyOf` does not guarantee preserving the encounter order of `LinkedHashSet`. If order is part of the API, use an ordered copy and wrap it as unmodifiable:

```java
public Set<String> rolesSnapshotInOrder() {
    return Collections.unmodifiableSet(new LinkedHashSet<>(roles));
}
```

This method creates a separate `LinkedHashSet` structure and wraps it in an unmodifiable view. Because the backing copy is not shared externally, callers have no direct access path to modify that structure.

If elements are mutable objects, both `rolesView()` and the set copies above still protect only the set structure. For sensitive domain data, return immutable value objects or properly copied DTOs.

## 12. Design Principles

- Use a view when you need a perspective over source data and accept an explicit backing relationship.
- Use an unmodifiable view to restrict modification rights through a reference; do not use it as a snapshot.
- Use a copy constructor when an independent structure is needed and the recipient should be able to modify the copy.
- Use `copyOf` when an independent structure is needed and the recipient should not be allowed to modify the collection.
- Distinguish shallow copy from deep copy; copying a collection does not automatically copy element objects.
- Only refer to data as a snapshot when the capture time and required level of stability have been defined.
- Do not create a snapshot from a concurrently mutating source without a defined consistency mechanism.
- Clearly document in the API whether the returned collection is a live view or a snapshot, whether it preserves encounter order, and whether it supports modification.

Views, copies, snapshots, and unmodifiable collections solve different problems. By understanding clearly what data is shared, who can mutate the structure, and whether element state is copied, you can design collection APIs that are safe, predictable, and aligned with data lifecycles.

## References

- [Java SE 21 API — `Collection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collection.html): collection contract and optional modification operations.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): `subList`, `copyOf`, ordering, and list contract.
- [Java SE 21 API — `Map`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html): backed views `keySet`, `values`, and `entrySet`, as well as `copyOf`.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): unmodifiable wrappers and current collection utilities.
- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): reverse-ordered view in Java 21.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design of encounter order and reverse views.

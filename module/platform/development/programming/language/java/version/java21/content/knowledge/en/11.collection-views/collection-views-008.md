# Working with Immutable Collections Supporting Two-Ended Reading and `reversed`

An unmodifiable collection can still provide a well-defined iteration order and allow reading elements at both ends. Since Java 21, `SequencedCollection`, `SequencedSet`, and `SequencedMap` standardize these operations, including `getFirst()`, `getLast()`, and `reversed()` for collections, along with the corresponding front/back read operations for maps.

An important point to note is that not every immutable collection has an encounter order. `List.of()` creates an unmodifiable list that still has positional order; `Set.of()` and `Map.of()` do not promise an iteration order. If you need a set or map that is both unmodifiable and order-preserving, choose an implementation with an encounter order and wrap it with the appropriate sequenced API.

In Java documentation, the standard term is *unmodifiable collection*. The word "immutable" in this lesson is used in the sense of a collection that disallows structural modification through the collection API; it does not implicitly mean that element objects are deeply immutable.

## Learning Objectives

After this lesson, you can:

- Read the first and last elements of a collection with an encounter order without modifying the collection.
- Use `reversed()` to iterate over an unmodifiable collection in reverse direction.
- Distinguish ordered lists from sets/maps that do not promise an encounter order.
- Create unmodifiable sequenced sets and sequenced maps that still preserve order.
- Understand the limits of unmodifiable wrappers, empty collections, and mutable elements.

## 1. An Unmodifiable Collection Can Still Have an Order

Mutability and encounter order are two separate properties:

- **Mutability** indicates whether a program can add, remove, or replace elements through the collection API.
- **Encounter order** indicates the order in which elements are encountered when iterating over the collection.

A list can disallow modification while still having positional order. A set can disallow modification and have linked order. Conversely, an unmodifiable set can still make no promise about iteration order.

| Collection | Unmodifiable | Encounter order guaranteed | Two-ended reading via Sequenced API |
|---|---|---|---|
| `List.of(...)` | Yes | Yes, by list order | Yes |
| `List.copyOf(source)` | Yes | Yes, by source iteration order | Yes |
| `Set.of(...)` | Yes | Not guaranteed | No `SequencedSet` contract |
| `Set.copyOf(source)` | Yes | Source order not guaranteed | No `SequencedSet` contract |
| `Map.of(...)` | Yes | Not guaranteed | No `SequencedMap` contract |
| `Map.copyOf(source)` | Yes | Source order not guaranteed | No `SequencedMap` contract |
| `Collections.unmodifiableSequencedSet(...)` | Not via wrapper | Yes, per underlying sequenced set | Yes |
| `Collections.unmodifiableSequencedMap(...)` | Not via wrapper | Yes, per underlying sequenced map | Yes |

`List` extends `SequencedCollection`, `SequencedSet` extends `SequencedCollection` and `Set`, while `SequencedMap` is a separate abstraction for maps with encounter order. Therefore, do not merely see the word "unmodifiable" and conclude that a collection supports `getFirst()`, `getLast()`, or `reversed()`.

## 2. Reading Both Ends of an Immutable `List`

In Java 21, `List` is a `SequencedCollection`. Therefore, lists created with `List.of()` and `List.copyOf()` can use `getFirst()` and `getLast()`.

```java
import java.util.List;

List<String> states = List.of("queued", "running", "completed");

System.out.println(states.getFirst()); // queued
System.out.println(states.getLast());  // completed
System.out.println(states);            // [queued, running, completed]
```

These two methods only read elements at both ends. They do not remove or change element positions.

If a collection may be empty, `getFirst()` and `getLast()` throw `NoSuchElementException`. They do not return `null` or `Optional` when no element exists. You can check beforehand:

```java
if (!states.isEmpty()) {
    System.out.println(states.getFirst());
}
```

`List.of()` does not accept `null` elements. `List.copyOf()` also does not accept a source collection containing `null` elements; that case throws `NullPointerException`.

### 2.1. Creating an Immutable `List` from an Existing Collection

`List.copyOf()` creates an unmodifiable list that preserves the source collection's encounter order and does not reflect subsequent structural changes to the source:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("draft", "review"));
List<String> stable = List.copyOf(source);

source.add("published");

System.out.println(stable.getFirst()); // draft
System.out.println(stable.getLast());  // review
System.out.println(stable);            // [draft, review]
```

`stable` cannot have elements added, removed, or replaced. Mutation methods such as `add`, `set`, `remove`, `addFirst`, and `addLast` are all unsupported.

If you simply need a fixed list known in advance, `List.of()` is more concise. If you need an unmodifiable list from existing data, `List.copyOf()` usually expresses intent clearly.

## 3. Iterating an Immutable Collection in Reverse with `reversed()`

`reversed()` was added to the sequenced interfaces in Java 21. The method returns a view with reversed encounter order. For an immutable list, this view also does not support modification.

```java
import java.util.List;
import java.util.SequencedCollection;

List<String> history = List.of("created", "validated", "stored");
SequencedCollection<String> newestFirst = history.reversed();

for (String event : newestFirst) {
    System.out.println(event);
}
```

Output:

```text
stored
validated
created
```

`reversed()` does not create a new list by copying and reversing elements. It returns a reverse-ordered view of the original collection. Therefore, you can use this view to read in reverse without creating a copy solely to reverse iteration order.

### 3.1. Reading Both Ends on a Reverse View

Front and back are determined according to the view's encounter order:

```java
List<Integer> values = List.of(10, 20, 30, 40);
SequencedCollection<Integer> reverse = values.reversed();

System.out.println(reverse.getFirst()); // 40
System.out.println(reverse.getLast());  // 10
```

On the reversed view, `getFirst()` corresponds to the last element of the original collection and `getLast()` corresponds to the first element of the original collection.

You can call `reversed()` on the view to regain the original-direction perspective:

```java
System.out.println(reverse.reversed()); // [10, 20, 30, 40]
```

Do not rely on the object identity of two views by comparing with `==`. Focus on encounter order and the data-reading contract rather than assuming the implementation must return the exact same view object.

### 3.2. Reversed Views Do Not Make a Collection Mutable

If the original collection does not support modification, the reverse view also disallows modification:

```java
List<String> fixed = List.of("first", "second");
SequencedCollection<String> reverse = fixed.reversed();

System.out.println(reverse.getFirst()); // second

// reverse.removeFirst(); // UnsupportedOperationException
// reverse.addLast("third"); // UnsupportedOperationException
```

`reversed()` changes the ordering perspective, not the collection's modification permissions.

## 4. Why Do `Set.of` and `Set.copyOf` Not Replace `SequencedSet`?

`Set.of()` and `Set.copyOf()` create unmodifiable sets, yet the `Set` API does not promise an encounter order. Iteration order of these sets is not guaranteed and may vary across runs or runtime versions.

```java
Set<String> colors = Set.of("red", "green", "blue");
```

Do not write business logic assuming that the first element of `colors` is always `red`, or the last element is always `blue`. The `Set<String>` return type also does not provide `getFirst()`, `getLast()`, and `reversed()`.

If you need an unmodifiable set that preserves insertion order, create a `LinkedHashSet` and wrap it with `Collections.unmodifiableSequencedSet()`.

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

SequencedSet<String> roles = Collections.unmodifiableSequencedSet(
    new LinkedHashSet<>(List.of("reader", "editor", "admin"))
);

System.out.println(roles.getFirst()); // reader
System.out.println(roles.getLast());  // admin
System.out.println(roles.reversed()); // [admin, editor, reader]
```

`LinkedHashSet` maintains encounter order in linked order. The sequenced wrapper prevents callers from mutating the set through the `roles` reference, while retaining two-ended read operations and `reversed()`.

### 4.1. Unmodifiable Wrapper and Ordered Snapshot

`Collections.unmodifiableSequencedSet(source)` is an unmodifiable view backed by `source`. If another reference modifies the underlying set, the view reflects that change:

```java
LinkedHashSet<String> backing = new LinkedHashSet<>(List.of("reader", "editor"));
SequencedSet<String> view = Collections.unmodifiableSequencedSet(backing);

backing.addLast("admin");
System.out.println(view.getLast()); // admin
```

If an ordered snapshot that cannot be modified through the returned API is needed, copy first and wrap the copy:

```java
static <E> SequencedSet<E> orderedSnapshot(SequencedSet<E> source) {
    LinkedHashSet<E> copy = new LinkedHashSet<>(source);
    return Collections.unmodifiableSequencedSet(copy);
}
```

The `LinkedHashSet` copy preserves the encounter order of the source sequenced set at copy time. The wrapper prevents recipients from changing the structure through the set API. Do not keep or share a mutable reference to `copy` elsewhere if you want to maintain the snapshot contract.

`Collections.unmodifiableSequencedSet()` does not automatically copy data and does not make element objects immutable.

## 5. Working with Immutable `SequencedMap`

`Map.of()` and `Map.copyOf()` return unmodifiable maps without guaranteeing encounter order. If you need to read the first/last mapping or iterate a map in reverse, use `SequencedMap`.

Java 21 provides read operations on `SequencedMap`:

| Method | Meaning |
|---|---|
| `firstEntry()` | Returns the first entry in encounter order; returns `null` if the map is empty |
| `lastEntry()` | Returns the last entry in encounter order; returns `null` if the map is empty |
| `reversed()` | Returns a reverse-ordered view of the map |
| `sequencedKeySet()` | View of keys in the map's encounter order |
| `sequencedValues()` | View of values in the map's encounter order |
| `sequencedEntrySet()` | View of entries in the map's encounter order |

Unlike `SequencedCollection.getFirst()` and `getLast()`, `firstEntry()` and `lastEntry()` return `null` when the map is empty. Check for null before reading the key or value from an entry.

### 5.1. Creating an Unmodifiable Map with Encounter Order

`LinkedHashMap` preserves the linked order of mappings. You can use it as the backing map for `Collections.unmodifiableSequencedMap()`:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.SequencedMap;

LinkedHashMap<String, Integer> backing = new LinkedHashMap<>();
backing.put("An", 8);
backing.put("Binh", 9);
backing.put("Chi", 10);

SequencedMap<String, Integer> scores =
    Collections.unmodifiableSequencedMap(backing);

System.out.println(scores.firstEntry()); // An=8
System.out.println(scores.lastEntry());  // Chi=10
System.out.println(scores.reversed().firstEntry()); // Chi=10
```

The wrapper preserves `LinkedHashMap` ordering and blocks write operations through `scores`. Operations such as `put`, `putFirst`, `putLast`, `remove`, `pollFirstEntry`, and `pollLastEntry` are unsupported through the wrapper.

### 5.2. Creating an Ordered Map Snapshot

If the source map is already a `SequencedMap`, you can copy into a `LinkedHashMap` and wrap as unmodifiable:

```java
static <K, V> SequencedMap<K, V> orderedMapSnapshot(
        SequencedMap<K, V> source) {
    LinkedHashMap<K, V> copy = new LinkedHashMap<>(source);
    return Collections.unmodifiableSequencedMap(copy);
}
```

The `LinkedHashMap` constructor iterates the source's entries and preserves the encounter order observed during copying. If the source only has type `Map` and lacks an encounter order contract, no reliable business order can be inferred from it; define the ordering before creating the snapshot.

## 6. Unmodifiable Sequenced Wrappers and Collection Factories

Java 21 adds sequenced wrappers in `Collections`:

| Method | Return type | Purpose |
|---|---|---|
| `unmodifiableSequencedCollection(c)` | `SequencedCollection<E>` | View disallowing modification of an ordered collection |
| `unmodifiableSequencedSet(s)` | `SequencedSet<E>` | View disallowing modification of a sequenced set |
| `unmodifiableSequencedMap(m)` | `SequencedMap<K, V>` | View disallowing modification of a sequenced map |

These wrappers are useful when an API needs to expose a sequenced type while restricting modification rights through the returned reference. They do not replace copying. If the source changes through another reference, the wrapper still reads the new state from the source.

For lists, `List.of()` and `List.copyOf()` already return unmodifiable lists with an encounter order. There is no need to wrap them again with `unmodifiableSequencedCollection()` if the API needs to preserve the `List` type and `List`-specific methods.

For sets or maps, if an encounter order is required, choose an ordered backing implementation such as `LinkedHashSet` or `LinkedHashMap`, then use the appropriate sequenced wrapper. `Set.of`, `Set.copyOf`, `Map.of`, and `Map.copyOf` are not choices for guaranteeing two-ended order.

## 7. Limits of Immutability

An unmodifiable collection prevents modification operations through the collection API, yet does not automatically make element objects immutable.

```java
final class UserProfile {
    private String displayName;

    UserProfile(String displayName) {
        this.displayName = displayName;
    }

    void rename(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }
}

UserProfile user = new UserProfile("An");
List<UserProfile> users = List.of(user);

user.rename("An Nguyen");
System.out.println(users.getFirst().displayName()); // An Nguyen
```

Elements cannot be added to or removed from the list, yet the `UserProfile` object can still be modified through the `user` reference. Therefore, when truly immutable data is required, use immutable elements or create element copies according to domain rules.

An unmodifiable wrapper is also not a security boundary if other code still holds a reference to the backing collection. If a snapshot needs to be published, create a separate copy and retain only the wrapper around that copy.

## 8. Empty Collections and Exceptions When Reading Both Ends

Behavior when a collection has no elements must be handled explicitly:

| API | When collection/map is empty |
|---|---|
| `SequencedCollection.getFirst()` | Throws `NoSuchElementException` |
| `SequencedCollection.getLast()` | Throws `NoSuchElementException` |
| `SequencedMap.firstEntry()` | Returns `null` |
| `SequencedMap.lastEntry()` | Returns `null` |
| `reversed()` | Returns an empty reversed view |

Example:

```java
List<String> empty = List.of();
System.out.println(empty.reversed()); // []

// empty.getFirst(); // NoSuchElementException
```

For maps:

```java
SequencedMap<String, Integer> emptyMap =
    Collections.unmodifiableSequencedMap(new LinkedHashMap<>());

System.out.println(emptyMap.firstEntry()); // null
System.out.println(emptyMap.lastEntry());  // null
```

Do not use the same check for collections and maps. For collections, check `isEmpty()` before calling `getFirst()` or `getLast()`. For maps, check whether the returned entry is `null`.

## 9. Choosing an API by Requirement

| Requirement | Appropriate choice |
|---|---|
| Fixed list needing front/back reading and reversing | `List.of()` or `List.copyOf()` |
| Unmodifiable set needing insertion order preserved | `Collections.unmodifiableSequencedSet(new LinkedHashSet<>(...))` |
| Unmodifiable map needing mapping order preserved | `Collections.unmodifiableSequencedMap(new LinkedHashMap<>(...))` |
| Only need to block writes via a reference while still seeing source changes | Unmodifiable sequenced wrapper over an existing backing collection |
| Need an independent ordered snapshot | Copy into `LinkedHashSet`/`LinkedHashMap` then wrap as unmodifiable |
| Only need an unmodifiable set/map without ordering requirements | `Set.of`/`Set.copyOf` or `Map.of`/`Map.copyOf` |

Before choosing an API, determine:

1. Is a stable encounter order needed?
2. Is reading first/last elements or reverse iteration needed?
3. Should the collection be a snapshot or a view reflecting source changes?
4. Is the recipient allowed to modify the collection structure?
5. Are the element objects mutable?
6. Can the collection or map be empty?

## 10. Usage Guidelines

- Use `getFirst()` and `getLast()` when a collection has an encounter order and two-ended reading is needed.
- Use `reversed()` to read in reverse; remember that the result is a view.
- Use `List.of()` or `List.copyOf()` when an unmodifiable list that preserves order is needed.
- Do not rely on the ordering of `Set.of`, `Set.copyOf`, `Map.of`, or `Map.copyOf`.
- Use `Collections.unmodifiableSequencedSet` or `unmodifiableSequencedMap` when a read-only sequenced wrapper is needed.
- Copy into `LinkedHashSet` or `LinkedHashMap` before wrapping if a snapshot preserving linked order is needed.
- Distinguish an unmodifiable collection from a deeply immutable object graph.
- Handle empty collections and empty maps separately according to each read method's contract.

Java 21 enables two-ended reading and reverse iteration on collections with encounter order via Sequenced Collections. When combining the right unmodifiable collection creation API with an ordered implementation, a program can expose read-only data while preserving ordering and the required read operations.

## References

- [Java SE 21 API — `SequencedCollection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): `getFirst`, `getLast`, `reversed`, and encounter order.
- [Java SE 21 API — `SequencedSet`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html): sequenced set and reverse-ordered view.
- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): first/last entry, sequenced views, and reverse-ordered map.
- [Java SE 21 API — `Collections`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html): unmodifiable sequenced wrappers.
- [Java SE 21 API — `List`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): `of`, `copyOf`, and list encounter order.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design goals and sequenced APIs added in Java 21.

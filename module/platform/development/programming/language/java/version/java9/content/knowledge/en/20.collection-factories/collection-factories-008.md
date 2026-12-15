# Value-Based Characteristics and Avoiding Identity Dependence

In Java 9, the `List.of()`, `Set.of()`, `Map.of()`, `Map.ofEntries()`, and `Map.entry()` factory methods create unmodifiable collections or entries. Collection objects created this way have **value-based characteristics**: programs should treat them as values defined by their contents rather than relying on the identity of individual objects.

This directly affects comparison, storage, and synchronization. Use `equals()` and `hashCode()` when working with values. Avoid using collection references as synchronization locks, and do not rely on whether two factory calls return the same instance.

## Objectives

- Understand the difference between value-based equality and object identity.
- Recognize the collection factory methods introduced in Java 9.
- Master the characteristics of unmodifiability, `null` rejection, handling duplicate elements or keys, and iteration order.
- Avoid identity-dependent operations such as reference comparisons, identity hash codes, and synchronizing on the collection itself.
- Choose the right collection factory and test against the API contract.

## 1. What Does Value-Based Mean?

Java has two different perspectives on objects:

| Perspective | Question | How to check |
| --- | --- | --- |
| Value equality | Do two objects represent the same content? | `equals()` and `hashCode()` |
| Identity | Do two variables point to the exact same object? | `==`, `System.identityHashCode()`, and operations based on the object's monitor |

For a value-based object, the API contract requires the program to care about the value the object represents. Instance identity is not part of the contract. Therefore, you must not assume that two collection creations with the same content will produce two distinct objects, or always produce the same object.

The factory may create a new instance or reuse an appropriate instance. The exact implementation may vary across Java versions or across runs. Programs that rely on identity become unstable even when the collection contents do not change.

Example of value equality:

~~~java
List<String> first = List.of("Java", "Kotlin");
List<String> second = List.of("Java", "Kotlin");

System.out.println(first.equals(second)); // true
~~~

Both lists have the same elements in the same order, so `equals()` returns `true`. This is the contract to use when comparing contents. There is no need—and you should not—check whether the two variables point to the same instance.

## 2. Collection Factory Methods in Java 9

Java 9 provides static factory methods to create concise, unmodifiable collections:

| API | Result | Key characteristics |
| --- | --- | --- |
| `List.of(e1, e2, ...)` | `List<E>` | Preserves element order; allows duplicates; rejects `null` |
| `Set.of(e1, e2, ...)` | `Set<E>` | Disallows duplicate elements per `equals()`; iteration order not guaranteed; rejects `null` |
| `Map.of(k1, v1, ...)` | `Map<K,V>` | Keys must be unique per `equals()`; values may duplicate; iteration order not guaranteed; rejects `null` keys/values |
| `Map.ofEntries(entry1, entry2, ...)` | `Map<K,V>` | Creates a map from multiple `Map.Entry`; keys must be unique; rejects `null` entries, keys, or values |
| `Map.entry(key, value)` | `Map.Entry<K,V>` | Creates an entry disallowing key/value changes; rejects `null` keys/values; the entry itself is value-based |

`List.of()`, `Set.of()`, and `Map.of()` also have zero-parameter overloads to create empty collections. These APIs return standard interfaces (`List`, `Set`, `Map`, `Map.Entry`); do not rely on internal implementation classes.

### 2.1. `List.of()`

`List.of()` creates an unmodifiable list and preserves the order of passed elements. Duplicate elements are allowed:

~~~java
List<String> languages = List.of("Java", "Java", "Kotlin");
System.out.println(languages);
~~~

Output:

~~~text
[Java, Java, Kotlin]
~~~

Lists compare in order: two lists are equal under `equals()` only if they have the same number of elements and corresponding elements are equal in the exact same order.

### 2.2. `Set.of()`

`Set.of()` creates an unmodifiable set. Two elements are considered duplicates if they are equal under `equals()`. If arguments contain duplicate elements, the factory throws `IllegalArgumentException` instead of silently dropping one.

~~~java
Set<String> languages = Set.of("Java", "Kotlin", "Go");
~~~

Set does not guarantee iteration order for collections created by `Set.of()`. Do not write logic or tests assuming elements will always be iterated in the order passed.

### 2.3. `Map.of()`

`Map.of()` accepts key/value pairs. Keys must be unique under `equals()`; values do not need to be unique. If duplicate keys exist, the factory throws `IllegalArgumentException`.

~~~java
Map<String, Integer> versions = Map.of(
    "Java", 9,
    "Kotlin", 8,
    "Go", 7
);

System.out.println(versions.get("Java")); // 9
~~~

The direct overloads of `Map.of()` support up to 10 key/value pairs. When creating a map from more than 10 pairs, use `Map.ofEntries()`.

### 2.4. `Map.ofEntries()` and `Map.entry()`

`Map.entry(key, value)` creates an entry that does not allow changing the key or value. `Map.ofEntries()` accepts these entries to create a map:

~~~java
Map<String, Integer> versions = Map.ofEntries(
    Map.entry("Java", 9),
    Map.entry("Kotlin", 8),
    Map.entry("Go", 7)
);
~~~

`Map.ofEntries()` is suitable when there are many key/value pairs or when data is already in entry form. If two entries have keys equal under `equals()`, map creation fails with `IllegalArgumentException`.

## 3. Common Characteristics to Remember

### 3.1. Unmodifiable

Collections created by the factories above do not support operations that alter structure or replace elements. Calls like `add`, `remove`, `clear`, `set`, `put`, or `replace` throw `UnsupportedOperationException`.

~~~java
List<String> names = List.of("An", "Binh");
names.add("Chi"); // UnsupportedOperationException
~~~

Do not call a mutator just to check whether a collection is modifiable in business logic. Choose the right collection type from the start and design APIs around the unmodifiable contract.

### 3.2. Rejects `null`

`List.of()` and `Set.of()` reject `null` elements. `Map.of()` and `Map.entry()` reject both `null` keys and `null` values. `Map.ofEntries()` also rejects `null` entries and entries with `null` keys or values.

Invalid input causes `NullPointerException` right during collection creation. If the data domain needs to represent absent values, express that state explicitly with an appropriate data type or choose an implementation whose contract supports `null`; do not pass `null` into these factories.

### 3.3. Unmodifiable collections do not mean deeply immutable

Factories protect the collection structure, not automatically turning inner objects immutable. If an element is a mutable object, the element's internal state can still change after the collection is created.

~~~java
final class Profile {
    private String displayName;

    Profile(String displayName) {
        this.displayName = displayName;
    }

    void rename(String newName) {
        this.displayName = newName;
    }

    String displayName() {
        return displayName;
    }
}

Profile profile = new Profile("Lan");
List<Profile> profiles = List.of(profile);
profile.rename("Lan Nguyen");
System.out.println(profiles.get(0).displayName()); // Lan Nguyen
~~~

The List still holds the `profile` element and prevents structural changes, but the `Profile` object inside has changed. This is collection-level unmodifiability, not deep immutability.

If an element is used as a map key or set member, be especially cautious when mutable state can change `equals()` or `hashCode()`. Such changes can cause lookup or membership checks to stop working as expected.

### 3.4. Iteration order

- `List.of()` preserves element order according to the arguments.
- `Set.of()` does not guarantee iteration order.
- `Map.of()` and `Map.ofEntries()` do not guarantee entry iteration order.

Only rely on ordering when the API contract guarantees it. If a result with a specific order is needed, choose an implementation with an appropriate ordering contract and test against that contract.

## 4. Avoiding Identity Dependence

The value-based nature of collection factories has three practical consequences.

### 4.1. Do not use `==` to compare contents

`==` checks whether two references point to the same object. It does not check whether two collections have the same elements.

~~~java
List<String> first = List.of("Java", "Kotlin");
List<String> second = List.of("Java", "Kotlin");

boolean sameContents = first.equals(second);
~~~

Use `equals()` for value equality. Do not write business logic based on the result of `first == second`, because instance identity is not guaranteed by the factory.

### 4.2. Do not rely on identity hash code

`System.identityHashCode(object)` produces a hash code tied to object identity, not the content-based hash code that collections use under the `hashCode()` contract. For value-based collections, identity is not stable data for classification or comparison.

If a value-based hash is needed, use `collection.hashCode()` and ensure element objects have consistent `equals()`/`hashCode()`. Do not use identity hash codes to generate business IDs or decide whether two collections have the same contents.

### 4.3. Do not synchronize on value-based collections

Do not use the collection created by these factories as a monitor:

~~~java
synchronized (List.of("Java", "Kotlin")) {
    // Do not use a value-based collection as a synchronization lock.
}
~~~

Synchronization relies on object identity. When identity is not part of the contract, two pieces of code may not lock on the same monitor as the author expects.

If a lock is needed, create a dedicated object with stable identity and keep it in an appropriate scope:

~~~java
private static final Object LOCK = new Object();

void updateSharedState() {
    synchronized (LOCK) {
        // Read or update shared state.
    }
}
~~~

In applications needing more complex synchronization mechanisms, use tools in `java.util.concurrent` suited to the problem. Value-based collections still serve only as data storage.

## 5. Distinguishing from Unmodifiable Wrappers

`Collections.unmodifiableList(list)` creates an unmodifiable view through the wrapper. If another piece of code still holds a reference to the original list and modifies it, the view reflects those changes.

By contrast, `List.of(e1, e2, ...)` creates an unmodifiable list from the provided elements; it is not a view observing a source list that continues to change. However, element objects can still be mutable as explained above.

| Criterion | `List.of()` factory | `Collections.unmodifiableList(source)` |
| --- | --- | --- |
| Modifying structure via returned collection | Unsupported | Unsupported via wrapper |
| External changes to source list | No source list wrapped as a view | Can reflect changes to `source` |
| Identity of returned collection | Value-based; must not rely on identity | Should not assume identity details beyond wrapper contract |
| Element state | Elements may be mutable | Elements may be mutable |

Choose a factory when you need an unmodifiable collection created directly from input values. Choose an unmodifiable view when you need to grant read access through a wrapper over a collection managed elsewhere and accept that changes from the source will be visible.

## 6. Complete Example Running on Java 9

The example below demonstrates factory methods, value equality, and several input conditions. The program does not inspect identity and does not depend on the iteration order of `Set` or `Map`.

**File:** `CollectionValueBasedDemo.java`

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

public class CollectionValueBasedDemo {
    public static void main(String[] args) {
        List<String> languages = List.of("Java", "Kotlin", "Go");
        List<String> sameValues = List.of("Java", "Kotlin", "Go");
        Set<String> topics = Set.of("java", "collections");
        Map<String, Integer> versions = Map.of("Java", 9, "Kotlin", 8);
        Map<String, Integer> moreVersions = Map.ofEntries(
            Map.entry("Java", 9),
            Map.entry("Kotlin", 8),
            Map.entry("Go", 7)
        );

        System.out.println(languages);
        System.out.println(languages.equals(sameValues));
        System.out.println(topics.contains("java"));
        System.out.println(versions.get("Java"));
        System.out.println(moreVersions.get("Go"));

        try {
            languages.add("Rust");
        } catch (UnsupportedOperationException exception) {
            System.out.println("list is unmodifiable");
        }

        try {
            Set.of("Java", "Java");
        } catch (IllegalArgumentException exception) {
            System.out.println("duplicate set element");
        }

        try {
            Map.of("Java", 9, "Java", 10);
        } catch (IllegalArgumentException exception) {
            System.out.println("duplicate map key");
        }

        try {
            List.of("Java", null);
        } catch (NullPointerException exception) {
            System.out.println("null elements are rejected");
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 CollectionValueBasedDemo.java
java CollectionValueBasedDemo
~~~

Output:

~~~text
[Java, Kotlin, Go]
true
true
9
7
list is unmodifiable
duplicate set element
duplicate map key
null elements are rejected
~~~

The output does not print the entire `Set` or `Map`, because iteration order for those collections is not guaranteed. The first `true` line is the result of comparing two lists using `equals()`.

## 7. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using `==` to compare two collections | Confusing identity with value equality | Use `equals()` |
| Using a collection as a `synchronized` lock | Monitor depends on object identity | Create a dedicated lock with stable identity |
| Using `System.identityHashCode()` as a content hash | Identity hash code does not reflect the collection's value contract | Use `hashCode()` |
| Passing duplicate elements to `Set.of()` | Set factory requires unique elements per `equals()` | Deduplicate or choose an API with duplicate behavior matching requirements |
| Passing duplicate keys to `Map.of()` or `Map.ofEntries()` | A Map cannot have two mappings with the same key per `equals()` | Normalize keys before creating the map |
| Passing `null` to a factory | These factories do not support null | Validate data or choose a collection with an appropriate null contract |
| Calling `add`, `remove`, or `put` | Factory collections do not support modification | Create a separate mutable collection if business logic requires updates |
| Assuming Set/Map iterates in input order | API does not guarantee that order | Use an implementation with an appropriate ordering contract |
| Assuming inner elements are also immutable | Collection only protects structure | Use immutable elements or copy data when deep immutability is required |

## 8. Practical Rules

1. Use `List.of()`, `Set.of()`, `Map.of()`, or `Map.ofEntries()` when data requires an unmodifiable collection.
2. Use `equals()` and `hashCode()` to compare or work with collection values.
3. Do not rely on `==`, `System.identityHashCode()`, or the identity of factory collections.
4. Do not synchronize on value-based collections; use a dedicated lock or appropriate synchronization utilities.
5. Check for duplicates and `null` before calling factories if data comes from external sources.
6. Do not assume the iteration order of `Set.of()`, `Map.of()`, or `Map.ofEntries()`.
7. Remember that an unmodifiable collection does not mean inner elements are also immutable.
8. Choose `Collections.unmodifiableList()` when you need a read-only view of a separately managed source list; understand that the view reflects changes from the source.

## 9. Self-Check

- Are two calls to `List.of("Java", "Kotlin")` guaranteed to return the same instance? No. Identity is not part of the value-based contract.
- Which operator or method should be used to compare two lists for equal contents? Use `equals()`.
- Does `Set.of("Java", "Java")` automatically remove duplicate elements? No. The factory throws `IllegalArgumentException`.
- Does `Map.of()` allow two keys equal under `equals()`? No. Duplicate keys cause `IllegalArgumentException`.
- Why should you not `synchronized` on a collection created by `List.of()`? Because synchronization depends on object identity/monitor, whereas the identity of value-based instances is not guaranteed.
- Does `List.of(profile)` make the `profile` object immutable? No. The list structure is unmodifiable, but the element object can still change.
- Do `Set.of()` and `Map.of()` guarantee iteration order? No. Do not rely on that order in application logic.

The core takeaway: **value-based collections are defined by their values, not by instance identity**. Compare with `equals()`, compute hashes with `hashCode()`, and use a dedicated lock when synchronization is needed. Java 9 factory methods provide concise, unmodifiable collection creation while requiring programs to respect contracts regarding `null`, duplicate elements, and iteration order.

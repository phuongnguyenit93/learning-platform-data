# Defensively Copying Collections When Accepting Data in a Constructor

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson explains how to protect collection-typed components during record creation so external code cannot silently alter the state represented by the record.

## Learning Objectives

After this lesson, you will be able to:

- Explain why a `final` field does not make the collection it references immutable.
- Use `List.copyOf`, `Set.copyOf`, and `Map.copyOf` to create unmodifiable collections.
- Distinguish structural copies (shallow copies) from deep copies.
- Recognize collection exposure through accessors or mutable inner elements.
- Choose an appropriate copying approach when ordering must be preserved, nulls are allowed, or nested data needs protection.
- Test that mutating an input collection after creating a record does not alter the record's data.

## 1. Why Do Records Need Defensive Copies?

Records are well suited to modeling value data. Components declared in the record header become `private final` fields with corresponding accessors.

Example:

```java
import java.util.List;

public record SearchRequest(String query, List<String> tags) {}
```

The `final` keyword guarantees that the `tags` field cannot be reassigned to another reference after initialization. However, it **does not make the `List` object pointed to by the field immutable**.

Example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("java", "record"));
SearchRequest request = new SearchRequest("records", source);

source.add("mutable");

System.out.println(request.tags());
// [java, record, mutable]
```

The record still holds the same reference to the `source` list. When the caller adds an element to that list, what is observed through `request.tags()` changes too.

This keeps the record from behaving like an independent data snapshot. If collection state is part of the record's value, the constructor should create a defensive copy before storing the component.

## 2. Using `List.copyOf` in a Compact Constructor

Since Java 10, `List.copyOf` has provided a way to create an unmodifiable list from an input collection. This API works normally in Java 16 and modern Java versions.

Example:

```java
import java.util.List;
import java.util.Objects;

public record SearchRequest(String query, List<String> tags) {

    public SearchRequest {
        query = Objects.requireNonNull(query, "query").strip();

        tags = List.copyOf(
                Objects.requireNonNull(tags, "tags")
        );

        if (query.isEmpty()) {
            throw new IllegalArgumentException("query is required");
        }
    }
}
```

In the compact constructor:

1. Validate `query` and normalize the string.
2. Verify that the `tags` collection is not null.
3. Create an unmodifiable list using `List.copyOf`.
4. Reassign the implicit parameter `tags` with the new list.
5. When the constructor body completes normally, the compiler assigns the final parameters to the component fields.

You do not write `this.tags = ...`. This is reassigning the implicit parameter of the compact constructor, following standard record initialization rules.

Usage:

```java
List<String> source = new ArrayList<>(List.of("java", "record"));
SearchRequest request = new SearchRequest("records", source);

source.add("changed");

System.out.println(request.tags()); // [java, record]

// request.tags().add("new");
// UnsupportedOperationException
```

The list stored inside the record is unaffected when the mutable source list changes. The accessor returns a list that cannot be modified via ordinary collection operations.

## 3. Checking for Null and Null Elements

`List.copyOf` rejects:

- A `null` input collection.
- Any `null` element inside the collection.

Both cases throw `NullPointerException`. If the record's contract requires both the list and every element to be present, this is usually the right behavior.

Example:

```java
List<String> valid = List.of("java", "record");
List<String> invalid = java.util.Arrays.asList("java", null);

// List.copyOf(valid);   // Valid
// List.copyOf(invalid); // NullPointerException
// List.copyOf(null);    // NullPointerException
```

If the domain permits null elements, `List.copyOf` is not suitable. You can create a private copy first and then wrap it with `Collections.unmodifiableList`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public record OptionalLabels(List<String> values) {

    public OptionalLabels {
        Objects.requireNonNull(values, "values");
        values = Collections.unmodifiableList(
                new ArrayList<>(values)
        );
    }
}
```

Here `new ArrayList<>(values)` creates a structural copy first, and `Collections.unmodifiableList` provides a view disallowing modifications through the accessor. Because the view wraps a private copy owned by the record, modifying the input collection does not affect the record.

Do not write `Collections.unmodifiableList(values)` directly if `values` is still a collection owned by the caller. That only creates a view disallowing modifications through the view; the caller can still mutate the original collection and alter the contents observed through the view.

## 4. Distinguishing Structural Copies and Deep Copies

`List.copyOf` creates an unmodifiable list, yet the copy is only of the **collection structure**. It does not automatically copy each object inside the list.

Example:

```java
import java.util.List;

final class MutableTag {
    private String name;

    public MutableTag(String name) {
        this.name = name;
    }

    public String name() {
        return name;
    }

    public void rename(String name) {
        this.name = name;
    }
}

public record TagGroup(List<MutableTag> tags) {
    public TagGroup {
        tags = List.copyOf(tags);
    }
}
```

Usage:

```java
MutableTag tag = new MutableTag("java");
TagGroup group = new TagGroup(List.of(tag));

tag.rename("changed");

System.out.println(group.tags().get(0).name()); // changed
```

Elements cannot be added to or removed from the record's list, yet the `MutableTag` element is still the same object as the input. If the caller mutates that object, the record observes the change.

Here is the difference:

| Copy type | What is copied | What can still be shared |
| --- | --- | --- |
| Structural copy (shallow copy) | List structure, element positions | Element objects |
| Deep copy | Structure and mutable objects per copy policy | Only intentionally shared objects or immutable types |

For `List<String>`, `String` elements are immutable, so a structural copy is usually sufficient. For lists of mutable objects, decide how to protect each element.

Mutable elements also affect the `equals()` and `hashCode()` methods automatically generated by records from component values. If an element's state changes after a record is used as a key in a `HashMap` or element in a `HashSet`, comparison and lookup outcomes can change unexpectedly. This is an important reason to prefer immutable element types.

## 5. Copying Elements When a Component Contains Mutable Objects

If the element type is mutable, one approach is creating a private copy of each element inside the constructor.

For example, assuming the mutable type `MutableTag` from the previous section:

```java
import java.util.List;
import java.util.Objects;

public record SafeTagGroup(List<MutableTag> tags) {

    public SafeTagGroup {
        tags = Objects.requireNonNull(tags, "tags")
                .stream()
                .map(tag -> {
                    Objects.requireNonNull(tag, "tag");
                    return new MutableTag(tag.name());
                })
                .toList();
    }

    @Override
    public List<MutableTag> tags() {
        return tags.stream()
                .map(tag -> new MutableTag(tag.name()))
                .toList();
    }
}
```

The constructor creates a new `MutableTag` object for each element. The accessor also returns a list of fresh copies, preventing callers from mutating the objects stored by the record.

`Stream.toList()` was added in Java 16 and returns an unmodifiable list. However, that list still holds mutable elements; thus the example must copy each `MutableTag` both on input and when returning data out.

If you can redesign the element type as a record or an immutable type, the solution is usually simpler and safer:

```java
// File: TagGroup.java; Tag is an immutable value type.
record Tag(String name) {}

public record TagGroup(List<Tag> tags) {
    public TagGroup {
        tags = List.copyOf(tags);
    }
}
```

`Tag` is a record with an immutable `String` component. In that case, a structural copy via `List.copyOf` is usually enough to protect both the list and its element values.

## 6. Outgoing Data Must Also Be Protected

Defensive copying in the constructor protects incoming data. However, if components can still be mutated via the accessor, the record can still be altered from outside.

Example:

```java
import java.util.List;

public record MutableItems(List<MutableTag> items) {
    public MutableItems {
        items = List.copyOf(items);
    }
}
```

The default `items()` accessor returns the stored list directly. The list cannot be modified structurally, yet the `MutableTag` elements can still be renamed.

There are three design directions:

1. Use immutable element types so deep copying is unnecessary.
2. Copy each element in the constructor and return copies of each element from the accessor.
3. Do not expose mutable objects externally; provide only read operations or immutable values.

If you override the accessor to return a copy, make sure that copy also protects the mutable elements inside. Writing only `return new ArrayList<>(items)` is still a shallow copy and does not stop callers from mutating elements.

## 7. Using `Set.copyOf` and `Map.copyOf`

Java provides analogous methods for `Set` and `Map`:

- `Set.copyOf(collection)` creates an unmodifiable Set.
- `Map.copyOf(map)` creates an unmodifiable Map.

Example:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public record AccessPolicy(Set<String> roles, Map<String, Boolean> permissions) {

    public AccessPolicy {
        roles = Set.copyOf(Objects.requireNonNull(roles, "roles"));
        permissions = Map.copyOf(
                Objects.requireNonNull(permissions, "permissions")
        );
    }
}
```

After creating the record, callers cannot add/remove roles or alter permission mappings via ordinary mutating operations.

Points to note:

- `Set.copyOf` does not guarantee element iteration order.
- `Map.copyOf` does not guarantee entry iteration order.
- `Set.copyOf` deduplicates elements according to Set rules.
- `Set.copyOf` and `Map.copyOf` reject nulls; Map rejects both null keys and null values.
- Structural copies do not automatically deep-copy mutable keys, values, or elements.

If order is part of the data contract, choose a collection type and copying approach that preserves order rather than relying on the iteration order of `Set.copyOf` or `Map.copyOf`.

## 8. Preserving Order When Snapshotting a Map or Set

If you need to preserve insertion order of a map, you can create a new `LinkedHashMap` and wrap it with `Collections.unmodifiableMap`:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public record OrderedSettings(Map<String, String> values) {

    public OrderedSettings {
        Objects.requireNonNull(values, "values");

        values = Collections.unmodifiableMap(
                new LinkedHashMap<>(values)
        );
    }
}
```

`new LinkedHashMap<>(values)` creates a private structure and preserves the source's iteration order as supplied by the source. `Collections.unmodifiableMap` prevents modifying the map through the reference stored in the record.

Similarly, if Set insertion order is needed:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.Set;

public record OrderedNames(Set<String> names) {

    public OrderedNames {
        names = Collections.unmodifiableSet(
                new LinkedHashSet<>(names)
        );
    }
}
```

The `unmodifiableMap` and `unmodifiableSet` wrappers do not copy data by themselves. Independence here comes from creating a private `LinkedHashMap` or `LinkedHashSet` before wrapping.

If order does not matter, `Map.copyOf` and `Set.copyOf` are usually more concise.

## 9. Snapshotting Input Collections and Concurrent Modification

When copying a collection, the input source should not be concurrently modified while the constructor is iterating over or copying it.

For example, if one thread adds elements while another thread runs `List.copyOf(source)`, the result may not reflect a consistent snapshot; some collections may also throw `ConcurrentModificationException`.

If a collection is shared across threads, synchronize using the mechanism provided by the collection's owner or take a snapshot where mutation is controlled. Do not treat a simple copy operation as an atomic transaction over an arbitrary mutable collection.

Defensive copying protects the record after it has been constructed. It does not by itself solve all synchronization issues of the source collection.

## 10. Nested Collections Need Layer-by-Layer Copying

One collection can contain another collection. Copying the outer layer does not protect the inner structures.

Example:

```java
import java.util.List;
import java.util.Objects;

public record MatrixRows(List<List<Integer>> rows) {
    public MatrixRows {
        rows = Objects.requireNonNull(rows, "rows").stream()
                .map(List::copyOf)
                .toList();
    }
}
```

In this example:

- Each row is copied with `List.copyOf`.
- Stream `toList()` creates an unmodifiable outer list.
- `Integer` is an immutable type, so per-element copying is unnecessary.

If the innermost elements are mutable objects, you must still copy elements per that type's policy. With deeply nested structures, clearly identify which layers can change and copy every layer reachable from outside.

## 11. Array Components Also Need Defensive Copies

Arrays are not Collections, yet they are mutable objects commonly used as record components. A `final` field only fixes the array reference; it does not prevent modifying individual elements.

Example:

```java
public record BytePayload(byte[] bytes) {

    public BytePayload {
        bytes = java.util.Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

The constructor clones the input array. The accessor is overridden to return another clone, preventing callers from altering the array stored by the record.

For multidimensional arrays, `clone()` only copies the outer array; sub-arrays remain shared. Copy each row if deep protection is needed:

```java
public record IntMatrix(int[][] values) {

    public IntMatrix {
        values = deepCopy(values);
    }

    @Override
    public int[][] values() {
        return deepCopy(values);
    }

    private static int[][] deepCopy(int[][] source) {
        java.util.Objects.requireNonNull(source, "source");

        int[][] copy = new int[source.length][];
        for (int i = 0; i < source.length; i++) {
            copy[i] = java.util.Objects.requireNonNull(
                    source[i], "row " + i
            ).clone();
        }
        return copy;
    }
}
```

Note: arrays use identity-based `equals()` and `hashCode()`, not deep content comparison. Consequently, a record with an array component may not provide the value equality you expect. If value semantics are needed, consider switching to an immutable collection or defining appropriate comparison logic.

## 12. How Do `Collections.unmodifiableList` and `List.copyOf` Differ?

Both APIs can produce a list that recipients cannot modify through the returned reference, yet their purposes and usage differ:

| Expression | Result | What if external source is mutated? |
| --- | --- | --- |
| `Collections.unmodifiableList(source)` | View disallowing edits via the view | Source changes can be observed through the view |
| `Collections.unmodifiableList(new ArrayList<>(source))` | View over a private copy | Source changes do not affect the copy's structure |
| `List.copyOf(source)` | Unmodifiable list containing the source's elements | Cannot be mutated via result; no reliance on identity or implementation |
| `List.copyOf(new ArrayList<>(source))` | Unmodifiable list from a newly created structural copy | Creates a clear snapshot boundary from the source collection |

If the goal is snapshotting an ordinary mutable collection, `List.copyOf(source)` is concise and standard. If an API accepts unmodifiable views that might reflect a mutable backing collection and you need complete isolation from that view, materialize a private structure first before creating an unmodifiable collection.

Do not confuse "cannot be modified through this reference" with "no other reference can modify the data." Defensive copying establishes a clear ownership boundary for the collection structure; protecting mutable elements must be addressed separately.

## 13. Designing Collection Components in Records

When designing a record with a collection, explicitly answer these questions:

1. Is the component required to be non-null?
2. Are null elements allowed?
3. Do element order and duplicates need to be preserved?
4. Might the caller mutate the source collection after creating the record?
5. Are the inner elements mutable?
6. Can the accessor return the stored collection directly?
7. Do nested collections or arrays require deep copying?
8. Does the record's equality align with the collection component's equality?

Example of a record storing a list of role names:

```java
import java.util.List;
import java.util.Objects;

public record UserRoles(String username, List<String> roles) {

    public UserRoles {
        username = Objects.requireNonNull(username, "username").strip();
        roles = List.copyOf(Objects.requireNonNull(roles, "roles"));

        if (username.isEmpty()) {
            throw new IllegalArgumentException("username is required");
        }
    }
}
```

Here, `String` is immutable, and `List.copyOf` creates an unmodifiable list while preserving order and duplicate elements from the source list. The record can therefore safely share the `roles` value through its accessor.

## 14. Testing Defensive Copies

Tests should verify two things:

- Mutating the source collection after creating the record does not alter the stored data.
- Callers cannot modify the collection structure through the accessor.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class SearchRequestTest {

    @Test
    void copiesInputList() {
        List<String> source = new ArrayList<>(List.of("java", "record"));

        SearchRequest request = new SearchRequest("records", source);
        source.add("changed");

        assertEquals(List.of("java", "record"), request.tags());
    }

    @Test
    void accessorReturnsUnmodifiableList() {
        SearchRequest request = new SearchRequest(
                "records",
                List.of("java")
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> request.tags().add("new")
        );
    }

    @Test
    void rejectsNullCollection() {
        assertThrows(
                NullPointerException.class,
                () -> new SearchRequest("records", null)
        );
    }

    @Test
    void rejectsNullElement() {
        List<String> source = new ArrayList<>();
        source.add("java");
        source.add(null);

        assertThrows(
                NullPointerException.class,
                () -> new SearchRequest("records", source)
        );
    }
}
```

For components containing mutable elements, add tests mutating the source objects after record creation and attempting to mutate objects obtained from the accessor. Tests must prove that both the structure and elements are protected according to the chosen contract.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only declaring the component `final` | Collection can still be mutated via another alias. | Make a defensive copy in the constructor. |
| Storing the input collection directly | Caller mutating source alters the record. | Use `List.copyOf`, `Set.copyOf`, `Map.copyOf`, or an appropriate private copy. |
| Only using `Collections.unmodifiableList(source)` | View still reflects changes from mutable source. | Copy the structure first, then wrap it. |
| Thinking `List.copyOf` deep-copies | Mutable elements can still change. | Copy each mutable element or use an immutable element type. |
| Using `Set.copyOf` when order matters | Iteration order is not guaranteed. | Use a `LinkedHashSet` snapshot if insertion order is part of the contract. |
| Using `Map.copyOf` when order matters | Entry iteration order is not guaranteed. | Use a `LinkedHashMap` copy and unmodifiable wrapper. |
| Forgetting nulls in a collection | `copyOf` throws `NullPointerException`. | Define null policy clearly and pick a matching copy strategy. |
| Copying arrays only in the constructor | Accessor can still expose the internal array. | Clone in both constructor and accessor. |
| Copying only the outer collection | Nested collections or arrays remain mutable. | Copy recursively according to the data structure. |
| Copying while source is concurrently modified | Snapshot may be inconsistent or copy may fail. | Synchronize or snapshot where modification is controlled. |

## 16. Practice Exercises

### Exercise 1: Protect an input list

Write a record `Course(String name, List<String> topics)` such that:

- `name` is non-null and non-empty after `strip()`.
- `topics` is non-null.
- The stored list is unmodifiable.
- Mutating the source list after creating the record does not affect the record.

**Reference answer:**

```java
import java.util.List;
import java.util.Objects;

public record Course(String name, List<String> topics) {
    public Course {
        name = Objects.requireNonNull(name, "name").strip();
        topics = List.copyOf(
                Objects.requireNonNull(topics, "topics")
        );

        if (name.isEmpty()) {
            throw new IllegalArgumentException("name is required");
        }
    }
}
```

### Exercise 2: Allow null elements

`List.copyOf` rejects null elements. Create a record `NullableValues(List<String> values)` that permits nulls while still making an independent structural copy and disallowing modification via the accessor.

**Reference answer:**

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public record NullableValues(List<String> values) {
    public NullableValues {
        Objects.requireNonNull(values, "values");
        values = Collections.unmodifiableList(
                new ArrayList<>(values)
        );
    }
}
```

### Exercise 3: Distinguish shallow copy and deep copy

A record stores `List<MutableTag>` and calls `List.copyOf` in its constructor. A caller can still rename a `MutableTag` and observe the change through the accessor. Why?

**Answer:** `List.copyOf` only protects the list structure. It still holds references to the element objects. You must copy each mutable element or switch to an immutable element type.

### Exercise 4: Preserve Map order

Write a record `OrderedSettings(Map<String, String> values)` such that the map is copied independently, unmodifiable through the accessor, and preserves insertion order.

**Reference answer:**

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public record OrderedSettings(Map<String, String> values) {
    public OrderedSettings {
        Objects.requireNonNull(values, "values");
        values = Collections.unmodifiableMap(
                new LinkedHashMap<>(values)
        );
    }
}
```

### Exercise 5: Protect a two-dimensional array

Why is `values.clone()` insufficient to protect `int[][] values`? What needs to be done?

**Answer:** `clone()` only copies the outer array; inner sub-arrays still share references. You must clone each row in the constructor and return a deep copy from the accessor if you want callers unable to modify internal data.

## Key Takeaways

A record's `final` field only fixes the reference; it does not make a collection immutable. When accepting collections from outside, make defensive copies inside the compact or canonical constructor. `List.copyOf`, `Set.copyOf`, and `Map.copyOf` are modern APIs for creating unmodifiable collections; they protect structure without automatically deep-copying mutable elements. Consider nulls, ordering, nested collections, and data returned from accessors. Test by mutating the source after record creation and attempting to mutate the collection via the accessor.

## References

- [Java API — List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java API — Set.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)).
- [Java API — Map.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)).
- [Java API — Collections.unmodifiableList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)).
- [Java Language Specification — Java SE 26, `8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).

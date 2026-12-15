# Unmodifiable Collections vs. Mutable Elements

## 1. Two Concepts to Separate

In Java, a collection may disallow adding, removing, or replacing elements, yet the objects referenced by the collection can still change their internal state.

For example, a `List<Profile>` may disallow calling `add` or `remove`, but if `Profile` has a `rename` method, calling code can still rename an element through a reference obtained from the list. The collection protects the structure holding the elements; it does not automatically freeze the element objects.

This is the difference between:

- **Unmodifiable collection:** membership or element order cannot be changed through that collection's API.
- **Deep immutability:** both the collection structure and the observable state of the objects inside cannot be changed.

Many collection APIs in Java provide structural unmodifiability. They do not by default create a deeply immutable object graph.

## 2. Example: Unmodifiable List Whose Elements Still Change

The following example creates a list using `List.of`. The list disallows adding elements, yet it still holds a reference to the `Profile` object. When the object is renamed, reading the element from the list again shows the new name.

```java
import java.util.List;

public class ShallowUnmodifiableDemo {
    static final class Profile {
        private String name;

        Profile(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }

        void rename(String newName) {
            this.name = newName;
        }
    }

    public static void main(String[] args) {
        Profile alice = new Profile("Alice");
        List<Profile> members = List.of(alice);

        alice.rename("Alicia");
        System.out.println(members.get(0).name());

        try {
            members.add(new Profile("Bao"));
        } catch (UnsupportedOperationException ex) {
            System.out.println("List structure is unmodifiable.");
        }
    }
}
```

Save the source code in `ShallowUnmodifiableDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all ShallowUnmodifiableDemo.java
java ShallowUnmodifiableDemo
```

Output:

```text
Alicia
List structure is unmodifiable.
```

The first line shows that the element changed state even though the list does not allow membership changes. The second line shows that attempting to add an element through the unmodifiable list throws `UnsupportedOperationException`.

`List.of` was added in Java 9. It creates an unmodifiable list and rejects `null` elements. The unmodifiability of the list does not mean the objects it contains are also immutable.

## 3. Unmodifiable View and Snapshot Are Two Different Approaches

Java provides ways to create unmodifiable collections with different behaviors toward the source collection.

### Collections.unmodifiableList: an unmodifiable view

`Collections.unmodifiableList(source)` returns a wrapper that prevents modifying the list through that wrapper. The wrapper still looks into the source list; if another reference modifies the source list, those changes are reflected when reading through the view.

```java
List<String> source = new ArrayList<>();
source.add("Java");

List<String> view = Collections.unmodifiableList(source);

source.add("Collections");

System.out.println(view); // [Java, Collections]
```

A view is not a copy. It protects the access path through the wrapper, but it does not control other references holding the source list.

### List.copyOf: an unmodifiable snapshot of elements

Since Java 10, `List.copyOf(source)` creates an unmodifiable list containing the elements of the source collection at the time of the call. Subsequent membership changes to the source list are not reflected in the result.

```java
List<String> source = new ArrayList<>();
source.add("Java");

List<String> snapshot = List.copyOf(source);
source.add("Collections");

System.out.println(snapshot); // [Java]
```

`List.copyOf` rejects a source collection containing `null` elements. The API guarantees the result is unmodifiable; you should not rely on it always creating a new list object because the implementation may reuse an appropriate unmodifiable collection.

### Creating an unmodifiable snapshot on Java 9

If Java 9 compatibility is required, you can copy the source structure first and then wrap the copy:

```java
List<String> snapshot = Collections.unmodifiableList(
        new ArrayList<>(source)
);
```

This creates a shallow copy of the element references. It decouples the new list structure from the source list, but it does not deep-copy each element.

## 4. A Collection Snapshot Is Still a Shallow Copy

`List.copyOf` and `new ArrayList<>(source)` copy element references; they do not clone the referenced objects. Therefore, if an element is a mutable object, changes to that object are still visible from the snapshot.

Example:

```java
Profile profile = new Profile("Chi");

List<Profile> source = new ArrayList<>();
source.add(profile);

List<Profile> snapshot = List.copyOf(source);

source.add(new Profile("Dung"));
profile.rename("Chau");

System.out.println(snapshot.size());          // 1
System.out.println(snapshot.get(0).name());   // Chau
```

The output demonstrates two things:

- The snapshot retains the count and order of references present at creation time, so the new element added to `source` does not appear in `snapshot`.
- The snapshot still holds the same reference to `profile`, so state changes to that object are visible when accessed through the snapshot.

This is a *shallow copy*. To achieve deep immutability, elements must also be designed to be immutable, or appropriate copies must be created for each element and nested objects.

## 5. Applying to List, Set, and Map

This principle applies across multiple collection types:

- For `List<E>`, an unmodifiable structure can still contain mutable `E` objects.
- For `Set<E>`, element objects can still change state. In particular, avoid mutating fields participating in `equals` or `hashCode` after an object has been added to a hash-based set.
- For `Map<K, V>`, an unmodifiable map can still contain mutable values. Avoid mutating state that affects `equals` or `hashCode` of a key while that key is being used in a hash-based map.

If the `hashCode` of a key or set element changes after insertion, the collection may fail to find the object via normal lookup or removal operations because the bucket location was determined based on the hash at insertion time.

Modern factory methods such as `List.of`, `Set.of`, `Map.of` (Java 9) and `List.copyOf`, `Set.copyOf`, `Map.copyOf` (Java 10+) create unmodifiable collections. They do not turn element or value objects into deeply immutable objects.

## 6. How to Design When Stable Data Is Needed

Choose the protection strategy according to actual requirements:

1. **Only need to prevent recipients from modifying the structure:** return an unmodifiable view if changes from the source owner should remain visible.
2. **Need to fix membership at publication time:** create a snapshot with `List.copyOf` on Java 10+ or copy and wrap with `Collections.unmodifiableList` on Java 9.
3. **Need unchanging elements:** use immutable element types, provide only read methods, and avoid exposing mutable state through getters.
4. **Need deep immutability for nested collections:** copy or convert each nested collection recursively; wrapping only the outermost collection is not enough.
5. **Need to protect sensitive data or internal state:** do not directly return internal arrays, lists, or mutable objects; return a copy or an appropriate immutable value type.

A `record` has components declared as `final`, but if a component is a mutable `List`, the record can still observe the list contents changing. For a record to have the desired level of deep immutability, its constructor must make an unmodifiable copy and the elements must also satisfy immutability requirements.

An unmodifiable collection does not automatically guarantee thread safety either. If the source collection of an unmodifiable view is modified concurrently, the application still needs appropriate synchronization. The wrapper only restricts mutating operations through the wrapper itself.

## 7. Review Checklist

- Was the collection created with an unmodifiable factory, a snapshot, or an unmodifiable view?
- Is there any other reference that can modify the source collection?
- Do the inner elements have mutable fields or state-mutating methods?
- Are nested collections copied/protected individually?
- Can keys in a `HashMap` or elements in a `HashSet` change their `equals`/`hashCode` after insertion?
- Does the API need a membership snapshot, deep immutability, or only to block mutations through a single access path?
- If shared across multiple threads, has synchronized access to the data source been designed?

Define the scope of "unmodifiable" clearly. A collection can protect its own structure while the objects inside still change. For deeply stable data, you must design the collection, its elements, and the references the application exposes.

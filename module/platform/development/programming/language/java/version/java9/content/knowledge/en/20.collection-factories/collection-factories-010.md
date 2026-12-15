# Verifying Immutability Across the Entire Object Graph

## Objectives

After this lesson, you will be able to:

- Distinguish an unmodifiable collection from a truly immutable object graph.
- Explain why `List.of`, `Set.of`, `Map.of`, and unmodifiable wrappers do not automatically make inner elements immutable.
- Distinguish an unmodifiable view from a defensive snapshot.
- Design nested objects so that all reachable state cannot be modified from outside.
- Verify immutability using tests across the container, nested collections, and referenced objects.

## 1. Collection Immutability and Object Graph Immutability

An **unmodifiable collection** prevents the caller from changing the collection structure through operations such as `add`, `remove`, `put`, or `clear`. However, the collection may contain objects that can still be mutated.

Example:

~~~java
List<StringBuilder> names = List.of(new StringBuilder("An"));
names.get(0).append(" Binh");
System.out.println(names.get(0));
~~~

Output:

~~~text
An Binh
~~~

You cannot add or remove elements of the list, yet you can still modify the contents of the `StringBuilder`. Therefore, an unmodifiable list does not mean all the data it references is immutable.

An **object graph** is the root object together with all objects reachable from it via references. If a root object contains a collection, the collection contains child objects, and a child object contains another collection, all those objects belong to the same graph.

A graph is only truly immutable when the caller cannot change the observable state of any object reachable from the root. This requires controlling all of the following:

- Collection structure at every level.
- State of each element object.
- Mutable references retained externally.
- Mutable values returned via accessors.
- Arrays or mutable structures nested inside objects.

There is no general JDK operation that can automatically turn any arbitrary object graph into an immutable one. Applications must design data types and ownership boundaries so that immutability is maintained from object creation.

## 2. Java 9 Collection Factories Create Unmodifiable Collections

Java 9 added factory methods for collections:

~~~java
List<String> names = List.of("An", "Binh");
Set<String> codes = Set.of("A1", "B2");
Map<String, Integer> scores = Map.of(
    "An", 9,
    "Binh", 10
);
~~~

These factories return unmodifiable collections. Key points to remember:

- `List.of(...)` preserves order and allows duplicate elements.
- `Set.of(...)` disallows duplicate elements; if duplicates are present, the call throws `IllegalArgumentException`.
- `Map.of(...)` disallows duplicate keys; a `null` key or value causes the call to fail.
- These factories do not accept `null` elements.
- Created collections do not support mutating operations; calling mutators like `add`, `remove`, `put`, or `clear` throws `UnsupportedOperationException`.

You can create maps with many entries using `Map.ofEntries(...)` and `Map.entry(key, value)`, also added in Java 9.

These factory methods protect the collection structure. They do not deep-copy or freeze the mutable state of individual elements. For example, `List.of(new StringBuilder("An"))` still contains a mutable `StringBuilder`.

## 3. Distinguishing an Unmodifiable View and a Defensive Snapshot

### 3.1. Unmodifiable view

`Collections.unmodifiableList(source)` creates a wrapper that prevents the caller from modifying the list through the wrapper. The wrapper still sees changes made directly to the original list:

~~~java
List<String> source = new ArrayList<>(List.of("An"));
List<String> view = Collections.unmodifiableList(source);

source.add("Binh");
System.out.println(view);
~~~

Output:

~~~text
[An, Binh]
~~~

The caller cannot invoke `view.add(...)`, but code still holding `source` can modify the data observed by the view. Thus, an unmodifiable view is not an independent snapshot.

### 3.2. Defensive snapshot

If you need to prevent changes to the input collection from affecting the new object, copy first and then wrap:

~~~java
List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(source)
);
~~~

Here the wrapper encloses a separate copy. Subsequent structural changes to `source` do not alter `snapshot`.

Java 10+ provides `List.copyOf`, `Set.copyOf`, and `Map.copyOf` to create unmodifiable collections from an input collection. These methods are not part of Java 9. They also only create a container-level snapshot: mutable objects inside still share references.

A **shallow snapshot** copies elements or references at the container level. A **deep copy** must create appropriate copies for mutable child objects. In immutable design, it is usually better to make child objects inherently immutable so there is no need to arbitrarily copy the entire graph.

## 4. Conditions for the Entire Graph to Be Immutable

A root object can be considered deeply immutable when every path from that object leads to state that cannot be modified by the caller. Such a design typically follows these principles:

1. **Use immutable value types whenever possible.** For example `String`, primitives, and value objects designed without mutators.
2. **Hold state in private final fields.** Do not provide setters or methods that mutate state after the constructor completes.
3. **Copy input collections.** Do not directly retain a mutable list, set, or map that the caller still owns.
4. **Protect collections when returning them.** Accessors must not return references to internal mutable collections.
5. **Inspect elements.** If elements are mutable, a collection wrapper is not enough; convert to an immutable representation or create appropriate copies.
6. **Protect arrays and mutable structures.** Copy when receiving data and do not directly return internal arrays.
7. **Apply recursively to child objects.** If a child object contains another collection or mutable object, the child object itself must also uphold the same conditions.

Immutability is transitive: a parent object cannot guarantee the entire graph is immutable if it contains a child object that still allows observable state changes.

## 5. Java 9 Example: Building an Immutable Data Tree

The following example creates a `Node` object holding a list of child nodes. Each node is `final`, keeps `private final` fields, has no setters, and copies the child list before wrapping it with `Collections.unmodifiableList`.

Create file **ImmutableGraphDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class Node {
    private final String name;
    private final List<Node> children;

    Node(String name, List<Node> children) {
        this.name = Objects.requireNonNull(name, "name");
        Objects.requireNonNull(children, "children");

        List<Node> copy = new ArrayList<>(children.size());
        for (Node child : children) {
            copy.add(Objects.requireNonNull(child, "child"));
        }

        this.children = Collections.unmodifiableList(copy);
    }

    public String getName() {
        return name;
    }

    public List<Node> getChildren() {
        return children;
    }
}

public class ImmutableGraphDemo {
    public static void main(String[] args) {
        Node leaf = new Node("leaf", List.of());

        List<Node> input = new ArrayList<>();
        input.add(leaf);

        Node root = new Node("root", input);

        // Modify input collection after creating root.
        input.clear();

        // Root still keeps the snapshot received in the constructor.
        System.out.println(root.getChildren().size());
        System.out.println(root.getChildren().get(0).getName());

        // Cannot change structure of the child collection.
        try {
            root.getChildren().add(new Node("other", List.of()));
        } catch (UnsupportedOperationException ex) {
            System.out.println("children: blocked");
        }

        // Example of a collection snapshot where elements remain mutable.
        List<StringBuilder> mutableItems = new ArrayList<>();
        StringBuilder item = new StringBuilder("before");
        mutableItems.add(item);

        List<StringBuilder> shallowSnapshot =
                Collections.unmodifiableList(new ArrayList<>(mutableItems));

        item.append("-after");
        System.out.println(shallowSnapshot.get(0));

        try {
            shallowSnapshot.add(new StringBuilder("new"));
        } catch (UnsupportedOperationException ex) {
            System.out.println("container: blocked");
        }
    }
}
~~~

Compile and run with Java 9:

~~~bash
javac --release 9 -Xlint:all -d out ImmutableGraphDemo.java
java -cp out ImmutableGraphDemo
~~~

Exact output:

~~~text
1
leaf
children: blocked
before-after
container: blocked
~~~

### 5.1. Why is this Node tree immutable?

- `Node` is a `final` class, so no subclass can be created to override behavior and add mutable state.
- `name` is a `String`, an immutable type.
- `name` and `children` are `private final` fields; there are no setters.
- The constructor checks for null and copies the entire child list into a new list.
- The new list is wrapped with `Collections.unmodifiableList`; callers cannot modify its structure through the getter.
- The elements of the list are `Node` instances that also obey the same invariants, so immutability is maintained recursively through the tree.

The example models a tree whose structure does not change after initialization. If the application requires graphs with cycles or sharing nodes by identity, design separate construction and identity management; do not add mutable references after the object has been published.

### 5.2. Why does the shallow snapshot still see changes?

The `StringBuilder` part shows that `shallowSnapshot` copied the container and blocked element additions, yet it still holds a reference to the `item` object itself. When `item.append(...)` runs, the value observed through the snapshot also changes.

This proves that verifying `add` is blocked only confirms the container is unmodifiable. To conclude that the entire graph is immutable, you must also inspect referenced objects.

## 6. Verifying Immutability of the Entire Graph

Do not merely write an assertion that `list.add` throws `UnsupportedOperationException` and conclude the whole graph is immutable. Identify the model's invariants and test every ownership boundary.

A test suite should include:

| Location to verify | Test | Expected result |
|---|---|---|
| Root collection | Attempt add, remove, clear | Blocked |
| Nested collections | Attempt to modify each child collection | Blocked |
| Constructor input | Modify source collection after creating object | Object unchanged |
| Accessor | Attempt to modify collection returned by getter | Blocked |
| Element objects | Attempt to call mutators or modify accessible fields | No path to mutate state |
| Internal arrays | Modify input array or returned array | Object unchanged |
| Map values | Attempt to modify object inside value | Graph state unchanged |

When testing a complex graph, traverse reachable nodes and apply checks appropriate for each type. An identity set can be used to avoid repeated traversal when multiple nodes reference the same object or when the graph has cycles. However, reflection alone cannot prove all immutability behavior: a method might mutate external state, call native code, or affect other resources. Type design and behavioral testing remain the primary proof.

## 7. Common Mistakes

### Only wrapping a collection with an unmodifiable wrapper

The wrapper blocks operations through the wrapper, but if other code retains the original collection, it can still modify the contents. Copy before wrapping if a snapshot is needed.

### Thinking `List.of` makes elements immutable

`List.of` protects the list structure. An element like `StringBuilder`, a mutable domain object, or a nested collection can still be changed.

### Copying a collection without copying or controlling elements

`new ArrayList<>(source)` only copies element references. If elements are mutable and still shared, internal state can still be modified.

### Returning internal arrays or collections directly

A `private` field is not enough if a getter returns a mutable reference. Return an unmodifiable view for collections or an appropriate defensive copy; for arrays, copy both upon receipt and upon return.

### Checking only the root node

A root node without setters can still reference a mutable child. Verification must follow references and confirm invariants at every level.

### Confusing snapshot with deep copy

A snapshot protects structural state at copy time. It does not automatically create independent copies of all child objects.

## 8. When to Use?

- Use `List.of`, `Set.of`, `Map.of` when constant, unmodifiable collections are needed and elements already satisfy ownership requirements.
- Use defensive copying combined with an unmodifiable wrapper when an independent snapshot is needed on Java 9.
- Use `List.copyOf`, `Set.copyOf`, `Map.copyOf` on Java 10+ when a container-level unmodifiable snapshot is needed.
- Design immutable value objects for elements and child nodes to guarantee immutability throughout the graph.
- Use deep copying when forced to accept mutable elements that the application cannot control or convert to an immutable representation.

## 9. Checklist

- [ ] Root collection does not allow the caller to modify its structure.
- [ ] Nested collections are also protected.
- [ ] Constructor does not directly retain references to caller-owned mutable collections.
- [ ] Accessors do not expose internal mutable collections or arrays.
- [ ] Element objects are all immutable or properly copied/converted.
- [ ] No setters or call paths mutate reachable state.
- [ ] Tested modifying inputs, modifying outputs, and modifying child objects.
- [ ] Clearly distinguished unmodifiable view, shallow snapshot, and deep immutability.

# Shallow Immutability, Deep Immutability, and Object Graphs

In functional programming, **immutable data** helps us reason that once a value is created, it will not silently change between processing steps. However, a Java class with `final` fields, a `record`, or a `List` that forbids calling `add` **is not necessarily deeply immutable**. If a property still points to an array, list, map, or another mutable object, its contents can continue changing through another reference path.

To understand this properly, we must view data as an **object graph**: objects are vertices; each reference field or collection element is an edge. The immutability of an object depends not only on whether the **root vertex** has setters, but also on **the vertices reachable from it**, the ownership of references, and whether anything can mutate state observed through the graph.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its content connects to pure functions, referential transparency, avoiding side effects, data structure sharing, value object design, and trade-offs around copying, memory, concurrency, and performance.

> **Scope:** Examples use Java 17 or later (`record`, `sealed interface` where needed); the `List.copyOf`/`Map.copyOf` APIs are from Java 10, `Stream.toList` from Java 16. We examine **immutability under API contracts and normal program semantics**, without relying on encapsulation-breaking reflection, `Unsafe`, or out-of-contract object mutation. Code blocks marked *anti-pattern* exist to explain bugs, not designs to adopt.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **non-reassignable variable**, **non-reassignable reference**, **unmodifiable object**, **shallow immutability**, and **deep immutability**.
2. Draw or describe object graphs, reference paths (*reachability*), and cases of **aliasing**.
3. Explain why `final`, `record`, `Collections.unmodifiableList`, or `List.copyOf` **do not automatically protect every nested object**.
4. Build immutable value objects using **defensive copies**, **APIs that do not leak mutable state**, and invariant checks in constructors/factories.
5. Distinguish **shallow copy**, **deep copy**, **snapshot**, **read-only view**, and **persistent structural sharing**.
6. Understand the role of **DAGs**, reference cycles, identity, and representing graph relationships via **immutable IDs**.
7. Avoid confusing **deep immutability** with **thread safety** or **safe publication**.
8. Verify scenarios such as **mutating the source after snapshot creation**, **mutating returned data**, **mutating nested elements**, and **sharing across versions**.
9. Evaluate the time/memory cost of deep copying versus sharing immutable nodes/values.
10. Choose the depth of immutability suited to the requirements, without over-copying or mechanically eliminating local mutation.

## 2. Three Concepts Frequently Confused

Suppose a Java variable references a list:

~~~java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("An");    // Valid.
names.add("Bình");  // Valid.

// names = new ArrayList<>(); // Does not compile: final variable.
~~~

Here:

- **The variable `names` cannot be reassigned** to another reference after initialization.
- **The `ArrayList` object is still modifiable** via `add`, `remove`, or `set`.
- **The `String` values are immutable**, yet the list structure holding them still changes.

| Phrase | Scope of guarantee | What must not be inferred |
|---|---|---|
| `final` on local variable | No reassigning the variable | The pointed-to object does not automatically freeze |
| `final` on instance field | After valid initialization, the field cannot be assigned a new reference by normal code | Target and child objects may be mutable |
| **Unmodifiable collection** | Disallows modification through the published collection API | Elements may be mutable; views still depend on backing objects |
| **Shallow immutability** | Direct state/top-level structure cannot be modified via the closed API | Reachable objects may still be mutable |
| **Deep immutability** | Observable values cannot change across the entire protected graph | Does not automatically eliminate I/O/clocks or guarantee all operations are pure |

**Foundational rule:** `final reference` and `immutable object` are **two different claims**.

## 3. Data Is a Graph, Not Just One Object

Consider the structure:

~~~java
record Address(String city) {}

record Profile(String name, java.util.List<Address> addresses) {}
~~~

The graph can look like this:

~~~mermaid
flowchart LR
    P["Profile<br/>name='An'"] --> L["List&lt;Address&gt;"]
    P --> N["String 'An'"]
    L --> A1["Address 'Hà Nội'"]
    L --> A2["Address 'Đà Nẵng'"]
    A1 --> S1["String 'Hà Nội'"]
    A2 --> S2["String 'Đà Nẵng'"]
~~~

Edges represent references from:

- `Profile` to the `List` object.
- `List` to the `Address` objects.
- `Address` to `String`.

If the list was created with `new ArrayList<>()` and another part of the program also holds a reference to it, that other part can add addresses. **The original record does not change its reference**, yet `profile.addresses()` returns different data after mutation.

### Reachability: What Lies Inside the Graph to Protect?

An object \(y\) is **reachable** from root \(x\) if there is a path through zero or more reference fields/collection elements from \(x\) to \(y\). Deep immutability of a **composite value** requires identifying precisely which reachable parts **belong to the value** and must be protected.

This does not mean every arbitrary object referenced by a field must be forbidden from changing across the whole system. For example, a service object might hold a logger or clock as a **dependency**, in which case you should not automatically treat **the entire service graph** as a deeply immutable value object. **Semantic boundaries** matter.

## 4. What Does Shallow Immutability Mean?

A **shallowly immutable** object keeps its direct fields/structural pointers stable, without guaranteeing that the values of referenced objects are also stable.

~~~java
import java.util.ArrayList;
import java.util.List;

record Team(String name, List<String> members) {}

List<String> aliases = new ArrayList<>(List.of("An"));
Team team = new Team("A", aliases);

aliases.add("Bình");

System.out.println(team.name());    // A
System.out.println(team.members()); // [An, Bình]
~~~

`Team.name` does not change; `Team.members` still holds the same initial reference, yet the list has gained an element.

**Common reasoning mistake:** seeing a record without setters and assuming the entire object is a snapshot. A record generates **`final` component fields**, accessors, `equals`/`hashCode`/`toString`, but does not automatically deep-copy the data passed in.

## 5. Deep Immutability Is a Transitive Contract

When saying a composite value is **deeply immutable**, we expect value observations belonging to its entire graph **not to change** after creation and publication.

Suppose:

~~~java
record City(String name) {}
record ImmutableTeam(String name, List<City> members) {
    ImmutableTeam {
        members = List.copyOf(members);
    }
}
~~~

If components are `String`/`City` containing immutable `String`, and callers cannot modify the list via the accessor, the data **belonging to the `ImmutableTeam` value** is immutable under the normal API.

~~~java
List<City> source = new ArrayList<>(
    List.of(new City("Hà Nội"))
);
ImmutableTeam frozen = new ImmutableTeam("Nhóm A", source);

source.add(new City("Huế"));

System.out.println(frozen.members().size()); // 1
// frozen.members().add(new City("Huế")); // UnsupportedOperationException.
~~~

Here the result is stable because:

1. The constructor creates a structural snapshot of `List` instead of keeping a mutable alias.
2. Each `City` element is a value object containing an immutable `String`.
3. The getter returns an unmodifiable list; there is no public path to mutate the list.

Point 2 **determines depth**. Replacing `City` with an object containing a mutable array would make the example lose deep immutability even though the constructor still calls `List.copyOf`.

## 6. Immutability Must Be Stated in Terms of Observable Behavior

Suppose we call:

~~~java
int before = frozen.members().size();
// Elsewhere, source has many elements added.
int after = frozen.members().size();
~~~

If the design guarantees deep immutability, `before == after` for the value under consideration. Regardless of whether callers keep references or not, observations through `frozen` must remain stable.

We can express this as:

\[
\forall t_1,t_2 \text{ after publication},\quad
\operatorname{value}(snapshot,t_1)=
\operatorname{value}(snapshot,t_2).
\]

This is a statement about **the value that the snapshot represents**; it does not mean:

- Every method on the object is pure if it can read a clock or perform I/O.
- The program cannot create a **new snapshot** with different data.
- The runtime performs zero internal mutations (such as an invisible cache beneath an abstraction).
- An external system outside the JVM like a database is snapshotted merely because the object holds an `id` field.

## 7. `final` Locks the Field, Not the Child Graph

~~~java
final class CounterHolder {
    private final java.util.concurrent.atomic.AtomicInteger value =
        new java.util.concurrent.atomic.AtomicInteger(0);

    int increment() {
        return value.incrementAndGet();
    }

    int current() {
        return value.get();
    }
}
~~~

The field `value` is `final`; yet the `AtomicInteger` object still changes on every call to `increment`. Moreover, `AtomicInteger` is **thread-safe for its own operations**, which does not make `CounterHolder` immutable.

### `final` and Assignment Syntax

~~~java
final StringBuilder text = new StringBuilder("A");
text.append("B"); // Valid, object data changes.

// text = new StringBuilder("C"); // Does not compile.
~~~

`StringBuilder` is a mutable object. Placing it in a `final` field of a record or class **does not turn it into a String**.

## 8. Records Are Not a Deep-Freeze Tool

~~~java
import java.util.ArrayList;
import java.util.List;

record BadOrder(String id, List<String> items) {}

List<String> items = new ArrayList<>(List.of("Bút"));
BadOrder before = new BadOrder("O-1", items);

items.add("Sách");
System.out.println(before.items()); // [Bút, Sách]
~~~

There is still a reference to `items` outside the object. That is **aliasing**.

A deeper variant:

~~~java
record BadBatch(List<StringBuilder> labels) {}

StringBuilder label = new StringBuilder("A");
BadBatch batch = new BadBatch(List.of(label));
label.append("B");
System.out.println(batch.labels().get(0)); // AB
~~~

Here **the list structure does not change**, yet **the element inside** mutates. Thus you cannot infer from a list forbidding `add` that every observation through the list is stable.

## 9. Aliasing Causes One Mutation to Propagate Across Multiple Reference Paths

~~~java
List<String> shared = new ArrayList<>(List.of("A"));

record Box(List<String> values) {}

Box left = new Box(shared);
Box right = new Box(shared);

shared.add("B");

System.out.println(left.values());  // [A, B]
System.out.println(right.values()); // [A, B]
~~~

In the graph:

~~~text
left  -> shared ArrayList <- right
                  ^
                  |
              caller variable
~~~

A single `shared.add("B")` operation changes what both `Box`es observe. This can break:

- Referential transparency of a computation on `Box`.
- Undo/redo snapshots.
- `equals` comparisons across points in time.
- Correctness of caches, map keys, or concurrently processed data.

### Mutating an Alias Does Not "Merge Two Root Objects into One"

`left != right` remain two distinct record instances. They **share one mutable child node**. To find the bug, you must trace **reference paths**, not only root identity.

## 10. Unmodifiable Views Differ from Snapshots

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.set(0, "X");

System.out.println(view); // [X, B]
// view.add("C"); // UnsupportedOperationException.
~~~

`Collections.unmodifiableList(source)` only wraps **mutation paths through the wrapper**. It **does not copy** the data and does not revoke modification rights from others holding `source`.

This is a **read-only view**, not an independent immutable snapshot.

A risky API example:

~~~java
final class UnsafeRegistry {
    private final List<String> items = new ArrayList<>();

    List<String> view() {
        return Collections.unmodifiableList(items);
    }

    void register(String item) {
        items.add(item);
    }
}
~~~

The caller cannot call `view().add`, yet the same view will display new entries after `register`. That **may be intentional design** for a live view; it is only wrong when the API promised an *immutable snapshot*.

## 11. `List.copyOf` Creates a Structural Snapshot, Not a Deep Copy of Elements

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(source);

source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]
~~~

`List.copyOf` (Java 10+) creates an **unmodifiable** list representing the source's elements at the time of taking a structural snapshot (given a valid mutable source with no concurrent mutation). It does not deep-copy individual elements:

~~~java
StringBuilder builder = new StringBuilder("A");
List<StringBuilder> source = new ArrayList<>(List.of(builder));
List<StringBuilder> snapshot = List.copyOf(source);

builder.append("B");
System.out.println(snapshot.get(0)); // AB
~~~

**Fact to remember:** the list **does not change structure**, yet the `StringBuilder` object inside the list **can change its contents**.

### Contract Details

- `List.copyOf` forbids `null` elements; null causes `NullPointerException`.
- If the argument is already an unmodifiable list satisfying implementation conditions, the API may **reuse the instance** instead of allocating a new one; **do not test immutability with `a != b`**.
- Copying from a collection being mutated concurrently without synchronization is not guaranteed to produce a consistent snapshot.
- `List.of(...)` creates an unmodifiable collection but **does not** deep-copy element objects.
- `Stream.toList()` returns an unmodifiable list (Java 16+) but **does not** turn mutable elements into immutable ones.

## 12. Arrays Must Be Copied Both on Input and on Output

Java arrays are mutable:

~~~java
byte[] bytes = {1, 2, 3};
bytes[0] = 99;
~~~

Anti-pattern:

~~~java
record BadPacket(byte[] payload) {}

byte[] input = {1, 2};
BadPacket packet = new BadPacket(input);

input[0] = 9;
System.out.println(packet.payload()[0]); // 9
~~~

An API with a true payload snapshot:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class PacketSnapshot {
    private final byte[] payload;

    PacketSnapshot(byte[] source) {
        Objects.requireNonNull(source, "source");
        this.payload = Arrays.copyOf(source, source.length);
    }

    byte[] copyPayload() {
        return Arrays.copyOf(payload, payload.length);
    }

    int size() {
        return payload.length;
    }
}
~~~

Copying on input prevents callers from mutating the source and altering the snapshot. Copying on output prevents callers from mutating the array returned by the getter.

~~~java
byte[] source = {1, 2, 3};
PacketSnapshot frozen = new PacketSnapshot(source);
source[0] = 99;

byte[] exported = frozen.copyPayload();
exported[1] = 88;

System.out.println(frozen.copyPayload()[0]); // 1
System.out.println(frozen.copyPayload()[1]); // 2
~~~

**Trade-off:** two copy passes cost \(O(n)\) in array size. If data is large and needs repeated processing, consider an immutable abstraction, explicit ownership, or sharing genuinely frozen data.

## 13. Getters Returning Mutable Collections Are a Common Vulnerability

~~~java
final class UnsafeCatalog {
    private final List<String> products =
        new ArrayList<>(List.of("Bút"));

    List<String> products() {
        return products; // Exposes internal state.
    }
}
~~~

A caller can do:

~~~java
UnsafeCatalog catalog = new UnsafeCatalog();
catalog.products().clear();
~~~

Although the `products` field is `private final`, callers can still mutate the **object** the field points to.

One option:

~~~java
final class CatalogSnapshot {
    private final List<String> products;

    CatalogSnapshot(List<String> source) {
        products = List.copyOf(source);
    }

    List<String> products() {
        return products; // Safe: Strings are immutable.
    }
}
~~~

This is an appropriate example of **directly returning an unmodifiable list** when **elements are also immutable**. There is no need to copy the list on every getter call when the API already guarantees stable structure and contents.

## 14. `List.copyOf` Does Not Fix Mistakes About Nested Objects

~~~java
import java.util.ArrayList;
import java.util.List;

final class EditableLine {
    private String title;

    EditableLine(String title) {
        this.title = title;
    }

    void rename(String next) {
        title = next;
    }

    String title() {
        return title;
    }
}

record ShallowInvoice(List<EditableLine> lines) {
    ShallowInvoice {
        lines = List.copyOf(lines);
    }
}

EditableLine line = new EditableLine("Bút");
ShallowInvoice invoice = new ShallowInvoice(List.of(line));
line.rename("Sách");

System.out.println(invoice.lines().get(0).title()); // Sách
~~~

`ShallowInvoice` **froze the list structure**, but did not freeze `EditableLine`. The graph still has a reachable mutable node.

The solution is to **convert mutable data into immutable values**:

~~~java
record LineSnapshot(String title) {}

record ImmutableInvoice(List<LineSnapshot> lines) {
    ImmutableInvoice {
        lines = List.copyOf(lines);
    }
}

List<LineSnapshot> lines = List.of(
    new LineSnapshot(line.title())
);
ImmutableInvoice snapshot = new ImmutableInvoice(lines);
~~~

If `LineSnapshot.title` is a `String` and contains no other mutable references, this snapshot does not depend on `line.rename(...)` being called in the future.

**Both elements and structure must be protected:** copying a list containing mutable objects is still insufficient.

## 15. `Map`, `Set`, and Similar Traps

`Map.copyOf` and `Set.copyOf` create unmodifiable containers but **do not deep-copy keys/values or elements**.

~~~java
import java.util.Map;

StringBuilder mutableValue = new StringBuilder("A");
Map<String, StringBuilder> snapshot =
    Map.copyOf(Map.of("k", mutableValue));

mutableValue.append("B");

System.out.println(snapshot.get("k")); // AB
~~~

If using a key whose `equals`/`hashCode` depends on mutable state, modifying the key can break hash map/set lookup even when **the container itself disallows put/remove**.

| API | Can container be mutated via reference? | Produces a deeply immutable graph? |
|---|---|---|
| `List.copyOf(source)` | No | No, only protects element structure |
| `Set.copyOf(source)` | No | No, elements can still be mutable |
| `Map.copyOf(source)` | No | No, keys/values can still be mutable |
| `Collections.unmodifiableMap(map)` | Not via wrapper | No; also a view of the backing map |
| Built from immutable keys/values + structural copy | Not via designed API | Possible, if all reachable value components are immutable |

**Java notes:** the `copyOf` factories above reject null by contract. `Set.copyOf` may deduplicate elements by equality; `Map.copyOf` does not guarantee iteration order. Do not use them when a business contract requires preserving a specific order without checking representation.

## 16. Structural Snapshot vs. Semantic Snapshot

Two different questions:

1. **Is the container structure detached from the source?** `List.copyOf` answers yes for valid mutable collections.
2. **Is the value represented through the container stable?** You must inspect each element and the objects reachable through them.

~~~text
Source:
MutableList -> MutableAddress("A")

List.copyOf:
ImmutableList -> SAME MutableAddress("A")

sourceAddress.rename("B")

Observed through ImmutableList: MutableAddress("B")
~~~

In this model, **structural copying is shallow**, not a full snapshot of the address contents.

A **semantic** snapshot of the address:

~~~java
record AddressSnapshot(String city) {}

static AddressSnapshot snapshotOf(EditableAddress source) {
    return new AddressSnapshot(source.city());
}
~~~

In this illustrative example, `EditableAddress` is a hypothetical mutable type with a `city()` method returning `String`. The key point is **capturing the observed `String` value** rather than retaining the mutable `EditableAddress` reference.

## 17. Deep Copy Differs from Deep Immutability

**Deep copy** is the **process** of creating new objects for the parts of the graph that need copying. **Deep immutability** is a **property/contract** of the result.

~~~text
Mutable source graph:
root0 -> list0 -> item0

Deep copy into new objects that are still mutable:
root1 -> list1 -> item1

Immediately after copy: two independent graphs.
Later: item1 can still be mutated!
~~~

A deep copy can return **independent mutable objects**; thus it is not automatically an immutable value.

Conversely, two immutable versions can **share the same immutable node**, without deep-copying every node.

### Comparison Table

| Strategy | Creates new objects | Do mutation paths still exist? | Usage |
|---|---|---|---|
| Alias `b = a` | No | Yes if `a` is mutable | Not a snapshot |
| Shallow copy | Top-level; may keep child references | Possibly via children | Requires graph inspection |
| Mutable deep copy | Many nodes across graph | Yes, via the separate copy | Isolating ownership |
| Deeply immutable snapshot | Protects every part of the value | Not via valid API | Stable values, pure core |
| Persistent structural sharing | Creates new nodes for changed parts, shares immutable nodes | Not on shared nodes | Efficient multiple versions |

**Core point:** the number of objects copied and the degree of immutability **are not synonymous**.

## 18. The Same Child Object Can Appear in Multiple Branches

A graph does not have to be a tree. One node can be **referenced by two parents**:

~~~text
         root
        /    \
      left   right
        \    /
         shared
~~~

If `shared` is immutable, **sharing a single instance** is usually safe and can save memory.

~~~java
record Tag(String label) {}

Tag shared = new Tag("IMPORTANT");
List<Tag> left = List.of(shared);
List<Tag> right = List.of(shared);

System.out.println(left.get(0) == right.get(0)); // true
~~~

If `shared` is mutable, both branches can see the mutation:

~~~java
StringBuilder sharedText = new StringBuilder("A");
List<StringBuilder> left = List.of(sharedText);
List<StringBuilder> right = List.of(sharedText);

sharedText.append("B");
System.out.println(left.get(0));  // AB
System.out.println(right.get(0)); // AB
~~~

**Deep copying can alter identity relationships:** if a cloning algorithm creates **two different copies** for the same child object, the target graph no longer preserves `left.child == right.child`. That may be right when the goal is **independent values**, yet wrong if identity/sharing is part of the business meaning.

To clone a graph while preserving alias relationships, the algorithm typically needs an **identity mapping table from source nodes to target nodes** (e.g., `IdentityHashMap`) and handling for revisiting nodes.

## 19. Reference Cycles Make Deep Copying Harder

An object graph can contain cycles:

~~~java
final class MutableNode {
    MutableNode next;
}

MutableNode a = new MutableNode();
MutableNode b = new MutableNode();
a.next = b;
b.next = a;
~~~

~~~text
a -> b
^    |
|____|
~~~

A naive recursive clone function:

~~~java
// Conceptual anti-pattern:
// Node clone(Node n) {
//     Node copy = new Node();
//     copy.next = clone(n.next);
//     return copy;
// }
~~~

can recurse infinitely or throw `StackOverflowError` on a cycle. A real graph-copying algorithm must:

1. Recognize already-visited nodes **by identity**, not just `equals`.
2. Have a mechanism to instantiate target nodes and register the mapping before traversing outgoing edges.
3. Handle multiple edges pointing to the same node.
4. Decide whether to preserve/drop cycles according to the **domain model**.

Do not confuse this with **forbidding all cycles** in immutable structures. Cyclic relationships can be represented using **immutable IDs** instead of requiring final objects to hold direct circular references.

## 20. Representing Cyclic Graphs with Immutable IDs

Example relationship:

~~~text
Node 1 --link--> Node 2
Node 2 --link--> Node 1
~~~

We can represent this using:

~~~java
record NodeValue(
    int id,
    String label,
    List<Integer> linkIds
) {
    NodeValue {
        linkIds = List.copyOf(linkIds);
    }
}
~~~

`NodeValue` does not need to point directly to another `NodeValue`. Edges are **IDs**, and each node is an immutable value object (provided `label` is a `String` and IDs are non-null).

A graph snapshot can hold:

~~~java
Map<Integer, NodeValue> nodesById;
~~~

and validate that:

- There are no duplicate IDs.
- Every link points to an existing ID, or there is an explicit policy for external links.
- There are no nulls if forbidden by contract.
- After freezing, no API mutates the map, edge lists, or node contents.

**Advantage:** the domain relationship has cycles, yet the graph of **Java references among value objects** does not need to form cycles. That separates the **domain graph** from the **heap reference graph**.

## 21. Complete Java 17 Example: Deeply Immutable Graph Snapshot

The code below is a **standalone**, compilable program with the class name `ImmutableGraphDemo`. It captures a snapshot from input records that have mutable edge lists, validates links, and traverses a cyclic graph without mutating the snapshot.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class ImmutableGraphDemo {
    private ImmutableGraphDemo() {}

    // Source may hold a mutable list from outside.
    record NodeInput(int id, String label, List<Integer> linkIds) {}

    // Each node in the snapshot is an immutable value object.
    record NodeSnapshot(int id, String label, List<Integer> linkIds) {
        NodeSnapshot {
            Objects.requireNonNull(label, "label");
            linkIds = List.copyOf(
                Objects.requireNonNull(linkIds, "linkIds")
            );
        }
    }

    static final class GraphSnapshot {
        private final Map<Integer, NodeSnapshot> nodes;

        GraphSnapshot(List<NodeInput> inputs) {
            Objects.requireNonNull(inputs, "inputs");
            Map<Integer, NodeSnapshot> draft = new HashMap<>();

            for (NodeInput input : inputs) {
                Objects.requireNonNull(input, "node input");
                NodeSnapshot frozen = new NodeSnapshot(
                    input.id(),
                    input.label(),
                    input.linkIds()
                );
                NodeSnapshot previous = draft.putIfAbsent(
                    frozen.id(), frozen
                );
                if (previous != null) {
                    throw new IllegalArgumentException(
                        "Duplicate node ID: " + frozen.id()
                    );
                }
            }

            // Every edge must point to an ID present in the snapshot.
            for (NodeSnapshot node : draft.values()) {
                for (int targetId : node.linkIds()) {
                    if (!draft.containsKey(targetId)) {
                        throw new IllegalArgumentException(
                            "Missing target: " + targetId
                        );
                    }
                }
            }

            this.nodes = Map.copyOf(draft);
        }

        Optional<NodeSnapshot> node(int id) {
            return Optional.ofNullable(nodes.get(id));
        }

        int size() {
            return nodes.size();
        }

        Set<Integer> reachableFrom(int startId) {
            if (!nodes.containsKey(startId)) {
                return Set.of();
            }

            // Mutation is confined to local variables of the traversal.
            Set<Integer> visited = new HashSet<>();
            ArrayDeque<Integer> pending = new ArrayDeque<>();
            pending.addLast(startId);

            while (!pending.isEmpty()) {
                int currentId = pending.removeFirst();
                if (visited.add(currentId)) {
                    for (int linkedId :
                            nodes.get(currentId).linkIds()) {
                        pending.addLast(linkedId);
                    }
                }
            }

            return Set.copyOf(visited);
        }
    }

    public static void main(String[] args) {
        List<Integer> linksOfOne = new ArrayList<>(List.of(2));
        List<NodeInput> input = new ArrayList<>(List.of(
            new NodeInput(1, "A", linksOfOne),
            new NodeInput(2, "B", List.of(1))
        ));

        GraphSnapshot snapshot = new GraphSnapshot(input);

        // Mutate both the edge list and the source after snapshot creation.
        linksOfOne.add(1);
        input.clear();

        System.out.println(snapshot.size()); // 2
        System.out.println(
            snapshot.node(1).orElseThrow().linkIds()
        ); // [2], not [2, 1].

        System.out.println(
            snapshot.reachableFrom(1).equals(Set.of(1, 2))
        ); // true, despite domain cycle 1 <-> 2.

        // Rejected via the published API:
        // snapshot.node(1).orElseThrow().linkIds().add(3);
    }
}
~~~

### Why Is This Snapshot Deeply Immutable Under the Chosen Model?

- `GraphSnapshot.nodes` is a `private final` map created from a structural copy.
- Each `NodeSnapshot` holds `int`, `String`, and `List<Integer>` protected via `List.copyOf`.
- `Integer` and `String` are immutable value objects under normal usage.
- `node` returns an immutable `NodeSnapshot`; there are no setters and no mutable lists exposed.
- `reachableFrom` mutates only local `visited`/`pending` variables and returns a `Set.copyOf`.
- Edges are just IDs, so cyclic relationships **do not** require mutable references between nodes.

### Practical Limitations

The constructor iterates over the source and copies it. If **another thread mutates the source concurrently during freezing**—for example without synchronization/ownership—we cannot promise a consistent snapshot. The example places a **precondition that the source remain stable during construction**.

Iteration order of `Map.copyOf` and `Set.copyOf` **is not guaranteed**; the check in `main` uses `Set` equality rather than assuming print order.

## 22. Deep-Copying a Multi-Level Composite Graph

When data has the shape:

~~~text
Report
  -> Map<String,List<TaskInput>>
       -> TaskInput
            -> List<String> tags
~~~

merely calling `Map.copyOf(source)` **is not enough**. If the map's values are mutable lists or `TaskInput.tags` is a mutable list, the snapshot still contains paths to mutable state.

You must **convert every mutable layer into immutable values**:

~~~java
record TaskInput(String name, List<String> tags) {}

record TaskValue(String name, List<String> tags) {
    TaskValue {
        java.util.Objects.requireNonNull(name, "name");
        tags = List.copyOf(tags);
    }
}

record ReportSnapshot(Map<String, List<TaskValue>> groups) {
    ReportSnapshot {
        Map<String, List<TaskValue>> draft = new java.util.HashMap<>();

        for (Map.Entry<String, List<TaskValue>> e : groups.entrySet()) {
            draft.put(e.getKey(), List.copyOf(e.getValue()));
        }
        groups = Map.copyOf(draft);
    }
}
~~~

This snippet assumes `TaskValue` was properly constructed via its constructor and that the `Map`/`List` contain no nulls. To convert mutable source data:

~~~java
static TaskValue freeze(TaskInput input) {
    return new TaskValue(
        input.name(),
        List.copyOf(input.tags())
    );
}
~~~

From the source `Map<String,List<TaskInput>>`, you must map **each `TaskInput` to a `TaskValue`**, collect into a `Map<String,List<TaskValue>>`, and then construct `ReportSnapshot`.

**Lesson:** there is no magic `copyOf` spell that automatically descends through every layer of data. You must know **which edge paths belong to the value** and **the type of each node**.

## 23. Freeze Pattern: Mutable Builder Then Publish Snapshot

Local mutation does not contradict the goal of immutable data if it is **encapsulated** before publication:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalizeTags(List<String> raw) {
    List<String> builder = new ArrayList<>(raw.size());

    for (String tag : raw) {
        builder.add(tag.trim().toLowerCase(java.util.Locale.ROOT));
    }

    return List.copyOf(builder);
}
~~~

**Conditions:**

1. `builder` is created by that exact invocation and not shared outside.
2. No other code mutates `raw` between reads if the function assumes a stable input.
3. After the result is created, no mutable reference remains capable of editing the output data.
4. Elements are immutable `String`s; `StringBuilder` is not used as a frozen payload.

From the caller's perspective, `normalizeTags` can behave as a pure function on valid inputs. **Unobservable local mutation** differs from **side effects on shared state**.

## 24. A Privately Owned Builder Does Not Guarantee Deep Immutability

Example:

~~~java
import java.util.ArrayList;

List<StringBuilder> builder = new ArrayList<>();
StringBuilder item = new StringBuilder("A");
builder.add(item);

List<StringBuilder> result = List.copyOf(builder);
item.append("B");

System.out.println(result.get(0)); // AB
~~~

Although `builder` is local, **item has an external alias and is mutable**. The result lacks deep immutability semantics.

To fix it:

~~~java
List<String> result = builder.stream()
    .map(StringBuilder::toString)
    .toList();
~~~

`StringBuilder.toString` captures the string value at conversion time; the resulting `String`s do not change when `item.append(...)` is called afterward. With a Stream reading a source while someone mutates `StringBuilder` concurrently, ownership/synchronization rules are still needed to guarantee a consistent snapshot.

## 25. Persistent Data Structures: Deep Immutability Can Share Nodes

Do not equate *deep immutability* with *full copying*.

An immutable linked list can reuse its tail:

~~~java
sealed interface PList<T> permits Nil, Cons {}
record Nil<T>() implements PList<T> {}
record Cons<T>(T head, PList<T> tail) implements PList<T> {}

PList<String> original = new Cons<>("B", new Nil<>());
PList<String> newer = new Cons<>("A", original);
~~~

~~~text
newer    -> Cons("A") --+
                        |
original -> Cons("B") <-+
                 |
                 v
                Nil
~~~

`newer` and `original` share **immutable nodes**. Creating `newer` does not mutate `original`. For prepending on this list type:

- One new node is created.
- The entire old tail is reused.
- New node cost is \(O(1)\).

**Important condition:** `T` must be a value type that cannot be mutated through an alias if you want all of `PList<T>` to be **deeply immutable**. With `PList<StringBuilder>`, the nodes are immutable, but the payload is not.

## 26. Shallow Sharing Is Safe When Shared Nodes Are Immutable

With two snapshots:

~~~text
version v0 -> root0 -> left0 / sharedRight
version v1 -> root1 -> left1 / sharedRight
~~~

Sharing `sharedRight` is completely fine if:

- The node and all values in that branch cannot be mutated.
- Updating v1 constructs only new nodes along the path that needs changing.
- There is no backdoor "sneakily mutating" a child of v0.

This is the **structural sharing** principle of persistent trees, vectors, and maps. It enables immutable snapshots without paying the cost of deep-copying all data on every update.

When keeping many versions, nodes reachable from any root still occupy memory. **Structural sharing saves allocations for unchanged parts, not the cost of managing history, payloads, or GC.**

## 27. `equals`/`hashCode` Can Be Broken by Mutable Elements

Consider a record using a mutable list as a component:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BadKey(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("A"));
BadKey key = new BadKey(tags);

Map<BadKey, String> lookup = new HashMap<>();
lookup.put(key, "matched");

tags.add("B"); // Changes value participating in equals/hashCode.

// After mutation, lookup.get(key) may fail to find the entry.
~~~

Hash-based collections assume keys have **stable equality/hashes while used as keys**. When components used by `record.hashCode()` change, hash lookup can search the wrong bucket.

**Do not claim it always returns null:** the new hash value could happen to land in the old bucket; the accurate statement is that the key contract is broken and lookup behavior is no longer reliable.

Replace with:

~~~java
record SafeKey(List<String> tags) {
    SafeKey {
        tags = List.copyOf(tags);
    }
}
~~~

When elements are `String`, `SafeKey` has components that are stable under normal API usage.

### Records Containing Arrays Have Another Trap

~~~java
record RawHash(byte[] bytes) {}

RawHash a = new RawHash(new byte[] {1, 2});
RawHash b = new RawHash(new byte[] {1, 2});

System.out.println(a.equals(b)); // false (arrays compare by reference).
~~~

Records do not automatically perform *deep equals* on arrays. If you need byte values with content-based equality, design a wrapper with defensive copying and use `Arrays.equals`/`Arrays.hashCode` appropriately. **Deep immutability** and **value equality** are two related contracts, not automatic substitutes for each other.

## 28. Nested Value Objects Should Guard Invariants at the Boundary

~~~java
record OrderLine(String sku, long unitCents, int quantity) {
    OrderLine {
        java.util.Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("invalid order line");
        }
    }
}

record OrderSnapshot(String id, List<OrderLine> lines) {
    OrderSnapshot {
        java.util.Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("blank order id");
        }
        lines = List.copyOf(lines);
    }
}
~~~

Here:

- `OrderLine` contains only `String` and invariant-checked integers.
- `OrderSnapshot` uses `List.copyOf` for structure.
- Callers cannot mutate the list or the `OrderLine`s via the public API.
- A new order is represented by a **new record** with a new list, without mutating the prior object.

Note: the `OrderLine` constructor throws an exception on invalid input. If user data is frequently invalid, parsing/validation at the boundary can return **`Result<OrderLine,ValidationError>`** to describe domain errors rather than relying on generic exceptions.

## 29. Passing Dependencies into Functions: Deep Immutability Supports Purity

A function taking a stable value object:

~~~java
static long totalQuantity(OrderSnapshot order) {
    return order.lines().stream()
        .mapToLong(OrderLine::quantity)
        .sum();
}
~~~

With a deeply immutable `OrderSnapshot` and an appropriate numeric domain, the call is easy to reason about and repeat. It neither reads global state nor mutates inputs.

However:

~~~java
static long totalQuantityWithRate(OrderSnapshot order) {
    return totalQuantity(order) * GlobalConfig.currentRate();
}
~~~

`GlobalConfig` here is a **hypothetical** external dependency that can change. Even though `order` is deeply immutable, the function still **has a hidden dependency** and is not necessarily pure.

**Deep immutability helps build pure functions, yet does not guarantee purity on its own.** You must inspect all reads/writes, time, RNG, exceptions, and external resources.

## 30. Sharing Snapshots Across Threads: Two Separate Conditions

An immutable graph is favorable for **multiple readers reading without locking nodes**, yet you must still **publish the reference properly under the Java Memory Model**.

~~~text
Writer:
  mutable builder
       |
       v
  freeze into GraphSnapshot
       |
       v
  publish root through synchronized channel
       |
       +--> Reader A holds root v1
       +--> Reader B holds root v1
~~~

Requirements:

1. **Object graph immutable after publication:** no thread mutates shared nodes or payloads.
2. **Safe publication/visibility:** readers see the initialized object and the new reference via a proper mechanism.

One way to publish the root:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<ImmutableGraphDemo.GraphSnapshot> published =
    new AtomicReference<>(initialSnapshot);

ImmutableGraphDemo.GraphSnapshot oldVersion = published.get();
published.set(newSnapshot);

// Old readers can still read oldVersion.
~~~

`initialSnapshot` and `newSnapshot` are snapshots created earlier as in the example; the snippet illustrates the reference-exchange mechanism.

**Why not just use a plain instance variable?** If one thread writes a new root while another reads without proper synchronization, the program can suffer visibility/race issues on **the variable holding the root**. Object immutability **does not** automatically solve publishing references at different times.

### `final` Field Semantics

Java has special memory-model rules for **properly initialized `final` fields**, provided the object does not let `this` escape during construction. They support observing initialized values, but do not replace all coordination mechanisms when version roots are updated multiple times. `AtomicReference`/`volatile`/locks remain useful for publication channels and version ordering.

## 31. An Immutable Object Does Not Mean a Thread-Safe Workflow

Even when each snapshot is immutable:

~~~text
Thread A: reads snapshot v1, decides to send email.
Thread B: publishes snapshot v2.
Thread A: sends email based on v1.
~~~

There is no mutation on the snapshot, yet **the business decision** can still be stale relative to the latest version.

To enforce a rule like "send only if the current revision is still v1", you need **compare-and-set, a version check, or a transaction** at the point of performing the side effect. Immutable data stabilizes the inputs to computation; **it does not automatically resolve races between decisions and external system effects**.

## 32. Risk of Leaking `this` in Constructors

Do not publish an object before its constructor finishes:

~~~java
// Conceptual anti-pattern:
// final class BadPublish {
//     private final List<String> values;
//
//     BadPublish(EventBus bus, List<String> source) {
//         bus.register(this); // this escapes too early.
//         this.values = List.copyOf(source);
//     }
// }
~~~

Here `EventBus` is an illustrative dependency. Other readers can observe the object **before all fields have been set**. Finish creating and validating the snapshot before publishing it through an appropriate mechanism.

This is why **immutability by design**, **completed construction**, and **safe publication** must be viewed as complementary constraints.

## 33. Deep Immutability and Data Outside the Heap

For example, a value object holding a file ID:

~~~java
record FileReference(java.nio.file.Path path) {}
~~~

This reference may not change, yet **the file contents at `path` can change**. Similarly:

- A fixed URL does not mean a fixed HTTP response.
- A fixed database row ID does not mean the row is not updated.
- A socket handle does not snapshot messages to be received.
- An injected `Clock` that still reads system time does not make time values fixed.

**A deeply immutable graph on the heap does not mean a snapshot of the environment outside the JVM.**

If business logic needs stable values, read the data at the boundary (with I/O and resource policies) and convert it into immutable value objects. If transactional consistency is needed, use transactions/snapshot isolation or the corresponding mechanism of the data source.

## 34. Snapshots of Multiple Fields Need Consistency at Capture Time

Suppose a mutable source object holds two related fields:

~~~java
final class EditableBalance {
    long incoming;
    long outgoing;
}

record BalanceSnapshot(long incoming, long outgoing) {}
~~~

If one thread updates both fields while another thread reads each field individually, this snippet:

~~~java
// Anti-pattern if source is being mutated concurrently:
// new BalanceSnapshot(source.incoming, source.outgoing);
~~~

can capture **two values from two different points in time**. The result is an immutable record, yet **the snapshot's contents may have been inconsistent from the start**.

A sound policy requires a **capture boundary**:

- Use a shared lock between writer and snapshot reader.
- Capture an atomically published immutable root.
- Use a version check and retry under a proper protocol.
- For databases, use appropriate transactions/snapshot isolation.

**Immutability after creation** does not by itself prove the snapshot represents a consistent state **during creation**.

## 35. The TOCTOU Problem: Checking Then Using Changing Data

*Time-of-check to time-of-use* (TOCTOU) occurs when you check a condition and later use state that may have been modified:

~~~java
// Anti-pattern if mutableOrder is shared:
// if (mutableOrder.approved()) {
//     paymentGateway.charge(mutableOrder.amount());
// }
~~~

If another thread changes `approved` or `amount` between the two operations, the program may act on state that no longer matches the checked condition.

Extract the data into an immutable snapshot:

~~~java
record PaymentDecision(String orderId, long cents) {}

static java.util.Optional<PaymentDecision> decidePayment(
    OrderSnapshot order,
    boolean approved
) {
    if (!approved) {
        return java.util.Optional.empty();
    }
    long total = order.lines().stream()
        .mapToLong(line ->
            Math.multiplyExact(line.unitCents(), line.quantity())
        )
        .reduce(0L, Math::addExact);
    return java.util.Optional.of(
        new PaymentDecision(order.id(), total)
    );
}
~~~

This function only produces a decision from the passed-in values; **it does not invoke payment itself**. The shell executes the transaction and must check version/idempotency if business conditions can change externally.

### Numeric Type Note

`Math.multiplyExact` and `Math.addExact` throw an exception on `long` overflow. That **does not mutate the snapshot**; however, if all large numeric inputs must be handled, choose `BigInteger` or return a `Result` describing arithmetic failure.

## 36. Benefits of Deep Immutability for Reasoning About Programs

With a truly immutable `OrderSnapshot`:

~~~java
long first = totalQuantity(order);
long second = totalQuantity(order);
~~~

We can reason that both computations for **the same input** produce the same result when:

- There are no side effects or hidden dependencies in `totalQuantity`.
- Nothing changes in `order`'s graph.
- Arithmetic domain conditions are identical.

Therefore, deep immutability supports:

1. **Referential transparency:** easily substituting a call with an equivalent result.
2. **Memoization:** cache keys/values do not change after computation.
3. **Parallel reads:** no conflicting mutations on immutable nodes.
4. **Reproducible tests:** inputs do not unexpectedly mutate after creation.
5. **Time travel/undo:** keeping an old snapshot whose contents cannot be altered by a new version.
6. **Structural sharing:** multiple roots safely sharing immutable nodes.

**Do not over-infer:** side-effecting functions can still accept immutable inputs, and a program with immutable objects can still have logic bugs.

## 37. Transformations Should Return a New Version

Instead of mutating an `OrderSnapshot`:

~~~java
static OrderSnapshot appendLine(
    OrderSnapshot original,
    OrderLine added
) {
    List<OrderLine> builder =
        new java.util.ArrayList<>(original.lines());
    builder.add(added);
    return new OrderSnapshot(original.id(), builder);
}
~~~

Example:

~~~java
OrderSnapshot v0 = new OrderSnapshot(
    "O-1",
    List.of(new OrderLine("A", 100L, 2))
);

OrderSnapshot v1 = appendLine(
    v0, new OrderLine("B", 500L, 1)
);

System.out.println(v0.lines().size()); // 1
System.out.println(v1.lines().size()); // 2
~~~

The function builds a new list and the constructor protects it with `List.copyOf`. This is **immutability across versions**, though it still copies the list structure, typically \(O(n)\) in the number of order lines.

For very large data with frequent point updates, consider persistent vectors/trees with **structural sharing**. There is no need to introduce such structures into every project when copies are small, infrequent, and easy to understand.

## 38. Memory and CPU Costs of Different Strategies

Suppose a collection has \(n\) elements and \(m\) versions need to be retained, each version modifying very little data:

| Strategy | Typical cost of a small update | Memory when keeping many versions | Trade-off |
|---|---|---|---|
| In-place mutation | Can be \(O(1)\) | Few copies | Loses old snapshots; aliasing and concurrency are harder |
| Full list/array copy | \(O(n)\) structural copy ops | Can be \(O(mn)\) slots/references | Easy to understand, good locality |
| Deep copy including payload | Depends on total graph size | Can be much larger | Isolates ownership, but expensive |
| Balanced persistent path-copy tree | Typically \(O(\log n)\) new nodes per point update | Typically \(O(n+m\log n)\) nodes in a simple model | More nodes/indirection, must manage roots |
| Sharing immutable value objects | No re-copying unchanged payloads | Saves shared parts | Requires value objects to be truly stable |

These estimates are **simplified models**, not guarantees for every library or every transformation. Unbalanced trees can have height \(O(n)\); bulk operations can replace most nodes; object overhead and cache locality also affect real-world timing.

### Graph Snapshot Cost

For a graph with \(V\) nodes and \(E\) edges, if you need to copy **each node once** and **each edge once**, building a typed graph snapshot typically takes around \(O(V+E)\) time and new structural data. This assumes small payloads or that payload copying costs are counted separately.

The `ImmutableGraphDemo` example creates one new `NodeSnapshot` and one new `List<Integer>` for edges, then maps the snapshot. It avoids recursive copying along every path in the graph: each ID has only one node value in the map.

## 39. GC and Snapshot Lifetimes

Immutable snapshots **are not automatically freed** just because a new version exists.

~~~text
history -> [root0, root1, root2]
current --------------------> root2

root0 -> old nodes
root1 -> old nodes + shared branch
root2 -> shared branch + new nodes
~~~

If old roots remain in:

- Undo history.
- Caches.
- Closures.
- Pending tasks.
- Long-lived requests.

then nodes reachable from them can remain retained. A very small root can indirectly keep many large objects alive.

**Distinguish three metrics:**

- **Allocated bytes:** total data allocated during execution.
- **Live/retained bytes:** data still reachable.
- **Peak heap:** maximum heap level, including objects not yet reclaimed by GC.

Do not treat having a garbage collector as a reason to skip a retention policy. If an application retains 1 million snapshots, **intentionally retained data** is not a "memory leak" in the sense of an accidentally lost object; yet it can still be an **over-budget memory design**.

## 40. When to Avoid Deep Copying

Deep-copying every object after every operation is usually unnecessary if:

1. Elements are already **String, Integer, BigInteger, records containing only value objects**, or suitable immutable values.
2. There is a **persistent collection** sharing immutable nodes.
3. Mutable ownership is cleanly transferred with no mutation paths remaining after freezing, under an appropriate contract.
4. Data is small and only a structural snapshot is needed, with elements managed externally as immutable IDs.

Conversely, a deeper snapshot is needed if:

- Input contains arrays, `StringBuilder`, mutable `Date`, or DTOs with setters.
- Nested collections can be mutated through aliases.
- The result must be a stable snapshot independent of the source.
- Another part of the system will continue mutating the source object.

**Choose the depth matching semantic boundaries.** Do not deep-copy a service object just because it is passed to a config-reading function; transform the data needed for decisions into a clearly scoped value snapshot.

## 41. Comparing Techniques in a Decision Table

| Need | Commonly suitable choice | What else to check |
|---|---|---|
| Prevent caller from altering a list continuously updated by a service | `Collections.unmodifiableList` if a **live view** is genuinely desired | Caller sees updates from service; thread safety |
| Need a structural snapshot of `List<String>` | `List.copyOf` | Nulls and source not mutated concurrently |
| Need a snapshot of `List<MutableItem>` | Convert each item to an immutable value then `List.copyOf` | No mutable references leaked |
| Need to encapsulate `byte[]` | Copy on input and on output | Copy cost, extraction API |
| Need a snapshot of nested Map/List | Copy/convert each layer, `Map.copyOf`/`List.copyOf` | Immutable keys/values and invariants |
| Need a graph with cycles | Value nodes + edge IDs, validated map | ID existence, uniqueness, cycle-safe traversal |
| Need to keep many similar versions | Persistent tree/vector/map | Retention, node sharing, performance |
| Need many readers, few writers | Immutable root + safe publication | Stale versions, CAS/transactions |
| Need to interact with external systems | Functional core processing snapshots, imperative shell for I/O | Resources, consistency, retries |

## 42. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| "Final field = immutable object" | Final locks the reference; the target can still mutate |
| "Records automatically protect all components" | Records do not deep-copy arrays/collections |
| "No setters = deep immutability" | Getters can return mutable aliases |
| "UnmodifiableList is a snapshot" | The wrapper is a view; the backing list can still change |
| "`List.copyOf` freezes everything" | It only creates an unmodifiable container, not a deep copy of items |
| "`Collection.of` containing mutable items is still deeply immutable" | Elements can still mutate |
| "Deep copy always produces immutable objects" | Clones can still be mutable |
| "Deeply immutable always requires deep copying" | Immutable nodes/values can be shared |
| "Immutable graphs cannot have cycles" | Domain graphs can use edge IDs and cycles |
| "Recursive clone is easy to use on any object graph" | Aliasing/cycles require identity tracking |
| "`Record.hashCode` is stable even with mutable components" | Mutable components can change the hash |
| "A record with an array compares byte contents automatically" | Array equality is by reference |
| "Immutable means thread-safe workflow" | Publication, version checks, and I/O coordination are still needed |
| "`AtomicReference` makes mutable nodes safe" | An atomic root does not lock mutations inside the graph |
| "Snapshotting a file reference snapshots the file" | The external file can change |
| "Multiple snapshots sharing nodes must copy to be safe" | Shared immutable nodes are safe and economical |
| "GC will immediately collect all old versions" | Nodes still reachable from roots/history are not collected |
| "Local mutation always breaks purity" | Encapsulated builder mutation can be unobservable |

## 43. Testing Shallow and Deep Immutability

A test **must not merely call `list.add` and expect an exception**. You need to test every mutation path that could appear through the API.

### Testing Source Mutation After Snapshot Creation

~~~java
static void testConstructionIsolation() {
    List<String> source = new java.util.ArrayList<>(
        List.of("A")
    );

    CatalogSnapshot snapshot = new CatalogSnapshot(source);
    source.add("B");

    if (!snapshot.products().equals(List.of("A"))) {
        throw new AssertionError("source mutation leaked");
    }
}
~~~

### Testing Mutation of Data Returned by a Getter

~~~java
static void testGetterIsolation() {
    CatalogSnapshot snapshot = new CatalogSnapshot(
        List.of("A")
    );

    try {
        snapshot.products().add("B");
        throw new AssertionError("getter exposed a mutable list");
    } catch (UnsupportedOperationException expected) {
        // Correct contract: list cannot be modified.
    }
}
~~~

In the second test, `try/catch` only checks **that the API forbids structural modification**. It **does not prove depth** if elements are not immutable `String`s.

### Testing Mutation of Nested Elements

~~~java
static void testNestedIsolation() {
    EditableLine mutable = new EditableLine("A");
    ImmutableInvoice snapshot = new ImmutableInvoice(
        List.of(new LineSnapshot(mutable.title()))
    );

    mutable.rename("B");

    if (!snapshot.lines().get(0).title().equals("A")) {
        throw new AssertionError("nested mutation leaked");
    }
}
~~~

### Testing Array Encapsulation in Both Directions

~~~java
static void testByteArrayIsolation() {
    byte[] source = {1, 2, 3};
    PacketSnapshot snapshot = new PacketSnapshot(source);

    source[0] = 9;
    byte[] exported = snapshot.copyPayload();
    exported[1] = 8;

    byte[] actual = snapshot.copyPayload();
    if (actual[0] != 1 || actual[1] != 2) {
        throw new AssertionError("byte array mutation leaked");
    }
}
~~~

When using standalone test snippets, place them in the same package/class matching the access visibility of the illustrative types. In projects, JUnit with clear assertions integrates well into CI.

## 44. Testing Cyclic Graphs and Data Preservation

With `ImmutableGraphDemo`:

~~~java
static void testFrozenCycle() {
    List<Integer> aEdges = new java.util.ArrayList<>(
        List.of(2)
    );
    List<ImmutableGraphDemo.NodeInput> input = List.of(
        new ImmutableGraphDemo.NodeInput(1, "A", aEdges),
        new ImmutableGraphDemo.NodeInput(2, "B", List.of(1))
    );

    ImmutableGraphDemo.GraphSnapshot graph =
        new ImmutableGraphDemo.GraphSnapshot(input);

    aEdges.add(1); // Source changes after freezing.

    if (!graph.node(1).orElseThrow().linkIds()
            .equals(List.of(2))) {
        throw new AssertionError("graph captured mutable edge list");
    }
    if (!graph.reachableFrom(1).equals(
            java.util.Set.of(1, 2))) {
        throw new AssertionError("cycle traversal incorrect");
    }
}
~~~

Here, the snapshot retains **two nodes and two edges** as at construction time, while the initial source can be freely edited afterward. Traversal uses `visited` so it does not loop infinitely through the cycle.

### Additional Cases Worth Testing

- Empty graph.
- A node pointing to itself.
- Two nodes forming a cycle.
- One node pointed to by multiple other nodes.
- Duplicate ID: constructor must reject.
- Edge to non-existent ID: constructor must reject.
- `null` in edge list: `List.copyOf` must reject.
- After freezing, mutating source lists and input lists does not change the snapshot.

**A passing test does not prove every object in the JVM is immutable.** It proves the **specific contracts** of the API you are designing.

## 45. Property-Based Testing and Invariant Statements

For a `freeze` function capturing valid inputs, we can state:

\[
\forall input,\quad
snapshot=freeze(input)
\implies
observe(snapshot)=observe(snapshot)\text{ after source mutation}.
\]

This states the concept. In real tests:

1. Generate a source graph with valid IDs and valid edges.
2. Create a snapshot.
3. Record observations of the snapshot, such as ID set, labels, edge lists, reachability.
4. Mutate the **mutable source** in ways generated by the generator.
5. Observe the snapshot again and compare.

Useful properties:

- **Construction isolation:** mutating the source after freezing does not change the snapshot.
- **Getter isolation:** snapshot state cannot be mutated via getter references.
- **Graph preservation:** nodes/edges match the data at freeze time.
- **Cycle termination:** traversal terminates on finite graphs with cycles.
- **Version preservation:** creating a new snapshot does not mutate an old snapshot.
- **Determinism:** identical input data under a stable model produces equivalent snapshot values.

**Limitation:** tests relying on `equals` of a record containing arrays may not check content values. Choose an oracle with matching semantics (e.g., `Arrays.equals` for byte arrays) and avoid letting tests **share the same bug** as the implementation.

## 46. How to Audit an API Claiming to Be "Immutable"

Before marking a data type as immutable, draw a **graph map**:

~~~text
Root:
  field A: String                  -> immutable
  field B: List<String>            -> copy on construction
  field C: List<MutableAddress>    -> NOT YET immutable
  field D: byte[]                  -> defensive copy in/out
  field E: Map<Key,Value>          -> inspect Key and Value
  field F: FileHandle             -> external resource, not a value
~~~

Then ask:

- Which objects can be mutated through **constructor input aliases**?
- Which objects can be mutated through **getter/output aliases**?
- Which nodes are **shared across multiple parents/versions**?
- Are there **cycles**, array fields, mutable keys, or nested collections?
- Does **identity** need to be preserved or only values?
- Is a consistent snapshot needed while the source has concurrent writers?
- How many versions will be alive simultaneously and who holds the roots?

No metric based simply on counting setters can replace understanding **graphs and ownership**.

## 47. Applied Exercises

**Exercise 1 — `final` does not mean immutable.** With `final List<String> values = new ArrayList<>();`, which operation is forbidden: `values = new ArrayList<>()` or `values.add("A")`? Why?

**Exercise 2 — Shallow record.** Given `record Team(String name, List<String> members) {}`. A caller passes an `ArrayList`, then calls `add` on the source list. Can observations through the record change?

**Exercise 3 — Live view.** Compare `Collections.unmodifiableList(source)` and `List.copyOf(source)` when `source` is mutated after both values are created. When might using a live view be intentional?

**Exercise 4 — Mutable elements.** Is `List.copyOf(List.of(new StringBuilder("A")))` deeply immutable? Predict what happens if `StringBuilder.append("B")` is called afterward.

**Exercise 5 — Reference paths.** Draw the graph `Root -> List -> MutableItem`, where a caller variable also points to `MutableItem`. Show the mutation path that alters the value observed through root.

**Exercise 6 — Defensive constructor.** Write a record `TagGroup(List<String> tags)` so mutations to the source list do not affect the snapshot; define the null-handling contract.

**Exercise 7 — State-leaking getter.** Why does `return internalArray;` in a getter of a class with `private final byte[] internalArray` break deep immutability? Fix the getter.

**Exercise 8 — Two-way copying.** A class copies an array in the constructor, yet its getter returns the internal array directly. Is it safe yet? Write two tests checking input alias and output alias.

**Exercise 9 — Nested Map.** With a mutable `Map<String,List<String>>`, why is `Map.copyOf(source)` insufficient to create an independent structural snapshot? Which layers must be copied?

**Exercise 10 — Mutable map key.** Why can using a record containing a mutable `List<String>` as a key in a `HashMap` lead to broken lookups after the list changes?

**Exercise 11 — Array equality.** Are two records `RawHash(new byte[]{1,2})` equal by `equals` if each record is created with a separate array? Why?

**Exercise 12 — Deep copy vs. deep immutability.** An algorithm deep-copies all nodes of a mutable graph and returns copied nodes that still have setters. Is the result deeply immutable? What benefit does it achieve?

**Exercise 13 — Sharing child objects.** Two branches point to the same child object. Under what condition is sharing safe? If cloning creates two separate child objects, might the identity difference matter?

**Exercise 14 — Cycles.** Given `a.next=b` and `b.next=a`, why might a recursive clone that does not track visited nodes fail to terminate?

**Exercise 15 — ID graph.** Represent the relation `1→2`, `2→1` using two value records and an immutable `Map<Integer,Node>`. How do you traverse from 1 without looping infinitely?

**Exercise 16 — Valid snapshot.** What should `ImmutableGraphDemo.GraphSnapshot` do when two nodes share the same ID or an edge points to a non-existent ID? Why validate before publishing?

**Exercise 17 — Local mutation.** A function uses a local `ArrayList` to build a `List<String>` and returns `List.copyOf(builder)`. Must the builder mutation be considered an observable side effect?

**Exercise 18 — Persistent sharing.** Suppose two versions share an immutable subtree. Why is it unnecessary to deep-copy that subtree on every update?

**Exercise 19 — Cost.** A balanced tree has \(n\) nodes, keeping \(m\) versions, each version modifying one leaf via path copying. Compare the number of new nodes with full copying, stating the model's assumptions.

**Exercise 20 — Deep immutability and purity.** A function accepts an immutable `OrderSnapshot` but reads `LocalDate.now()` inside. Is it a pure function merely because its input is immutable?

**Exercise 21 — Safe publication.** Why does publishing a new `GraphSnapshot` across threads require an appropriate coordination channel, even though each graph is already immutable?

**Exercise 22 — Consistent snapshot.** One thread updates two related fields while another thread reads each field separately and constructs an immutable record. Why might the resulting record not represent any consistent state?

**Exercise 23 — TOCTOU.** A system checks `approved` from a mutable order and later reads `amount` to charge payment. Propose how to use an immutable snapshot and version check to mitigate this bug.

**Exercise 24 — Isolation testing.** Outline four independent tests: mutating the source, mutating the getter result, mutating a nested element, and testing a graph with cycles.

**Exercise 25 — External reference.** Is a record holding a `Path` to a file deeply immutable regarding **file contents**? If a content snapshot is needed, which layer must perform I/O?

**Exercise 26 — Synthesis design.** Build an API for `OrderSnapshot(id, List<OrderLine>)` with `OrderLine(sku,unitCents,quantity)`. Require non-mutability from source/getters, valid invariants, and support `appendLine` returning a new version.

### Answer Hints

1. `values = ...` is forbidden because a `final` variable cannot be reassigned. `values.add("A")` remains valid because the `ArrayList` object is mutable.
2. Yes. The record keeps the same source list reference; if the backing list changes, `team.members()` can observe the new list.
3. An unmodifiable wrapper is a **live view**; `copyOf` detaches a structural snapshot from a mutable source. A live view makes sense if the API wants readers to **observe changes** from the owner without being able to mutate it themselves.
4. No. `StringBuilder` is still mutable; if someone keeps a reference to the builder and appends, the element in the list will show `AB`.
5. `Root -> List -> MutableItem <- caller`; caller invokes a setter on `MutableItem`, and readers via `Root` see the new value.
6. `record TagGroup(List<String> tags) { TagGroup { tags = List.copyOf(tags); } }`. Under this policy, a null list or null element is rejected with `NullPointerException`; each `String` element is immutable.
7. The getter returns an alias to the internal array; callers can execute `copy[0]=...` on that very array. Return `Arrays.copyOf(internalArray, internalArray.length)`.
8. Not yet. The constructor copy blocks source aliases, but the getter still leaks mutable state. Test mutating the source after creation and mutating the array returned by the getter, re-reading the snapshot after each step.
9. `Map.copyOf` only detaches the map; it still holds references to mutable list values. You must create a list copy for **each value**, then build a map copy; if items are mutable objects, snapshot items as well.
10. `record.equals/hashCode` depends on the list component. If the list changes, the hash may differ from when `put` ran and `get` may fail to find the right bucket.
11. Not equal under default `record.equals`, because the array component uses reference `equals`, not byte-content comparison.
12. No. Cloned instances still have setters and mutable state. Deep copying can separate ownership and reduce the impact of source mutations, yet does not create an immutable API.
13. Sharing is safe if the node and all relevant value parts have no valid mutation paths. Splitting a shared node into two instances can alter identity relationships if the domain cares about aliases/object identity.
14. Cloning by following `next` runs `a→b→a→...`. You need a table of visited nodes by identity and a mechanism to create copies before continuing traversal.
15. E.g., `NodeValue(1,"A",List.of(2))` and `NodeValue(2,"B",List.of(1))`; store in a copied map; traverse with `Set<Integer> visited`.
16. Reject with clear validation errors. If duplicate IDs/dangling edges were allowed without a policy, the snapshot could be inconsistent; checking before publication preserves invariants.
17. Not necessarily. If the builder stays within scope, leaks no references, inputs are stable, and output elements are immutable, local mutation is an unobservable implementation detail.
18. Because the subtree is immutable, all versions read the same contents; only new nodes along the changed path need to be created. Deep-copying unchanged branches wastes memory and adds no extra safety.
19. Full copy per update may create \(O(n)\) nodes, so \(m\) updates take \(O(mn)\). Path copying on a balanced tree creates \(O(\log n)\) nodes per update, adding \(O(m\log n)\) nodes plus the initial tree. Must assume balanced tree, small updates, and shareable node contents.
20. No. The function still depends on the environment clock; pass `LocalDate` as a parameter to the pure core and read the clock in the shell.
21. Immutable nodes do not guarantee that an ordinary root variable read/written by multiple threads has proper visibility and ordering. Use `AtomicReference`, `volatile`, locks, or an equivalent publication mechanism.
22. A reader may grab one field before an update and the other after the update, forming a combination that was never a valid state; locks, an atomically published immutable root, or a version protocol are needed.
23. Build a decision snapshot containing revision, approval status, and amount, verifying invariants on a single version. When paying, the shell must check revision/transaction or appropriate idempotency.
24. Copy or freeze, then respectively mutate the input list, attempt to mutate getter output, mutate source items via alias, and verify cyclic graph traversal with `visited`. The snapshot must still yield initial data and traversal must terminate.
25. No. The record can hold a stable Path while file contents still change. The I/O layer must read/capture bytes or text, handle resource closing/errors, and return a value snapshot.
26. Enforce non-blank `sku`, `unitCents>=0`, `quantity>0` in `OrderLine`; `OrderSnapshot` holds a valid ID and `List.copyOf(lines)`; use immutable value objects. `appendLine` creates a new list and constructs a new `OrderSnapshot`, preserving the old version.

## 48. Self-Check: Do You Truly Understand the Graph?

Think about a data type currently used in a project:

~~~text
Record/Class Root
   ├─ String ID
   ├─ List<Entity>
   │    ├─ Entity.metadata : Map<String,Object>
   │    └─ Entity.payload  : byte[]
   └─ Cache / Service reference
~~~

Answer:

1. Which fields belong to the **business value**, and which fields are **runtime dependencies**?
2. Who can mutate `Entity`, `metadata`, each value in the map, and `payload`?
3. Does any getter API directly expose a mutable array/collection?
4. If we call `List.copyOf(entities)`, which mutation paths still exist?
5. Should we design `EntitySnapshot` containing only value objects, leaving caches/services outside it?
6. If the snapshot is used across multiple threads, how is the root published?
7. If 10,000 versions are retained, which node types and payloads may stay alive for a long time?
8. Which tests prove **the old value does not change after source mutations**?

You do not necessarily answer "deep-copy everything." A good answer is a **clear value boundary**, with ownership, deep immutability precisely where needed, and reasonable performance/concurrency policies.

## 49. Deeply Immutable Data Design Checklist

1. **Value boundary:** Which nodes belong to the snapshot, and which references are merely dependencies?
2. **Root:** Are there setters, mutating methods, or exposed mutable fields?
3. **`final`/`record`:** Is locking a reference being confused with locking child objects?
4. **Constructor input:** Does the caller retain a mutable alias to stored objects?
5. **Getter output:** Does it return a modifiable internal array/list/map?
6. **Collections:** Are unmodifiable views distinguished from snapshot copies?
7. **Nested values:** Have list elements, map keys/values, and child objects been checked?
8. **Arrays:** Are they copied on input and output if immutability is required?
9. **Nulls:** Do `List.copyOf`, `Set.copyOf`, `Map.copyOf` match the null policy?
10. **Equality:** Can mutable component types break `equals/hashCode`?
11. **Object identity:** Does deep copying lose meaningful alias relationships?
12. **Graph cycles:** Do freeze/clone algorithms support cycles, or are edges modeled with IDs?
13. **Graph validity:** Are duplicate IDs or edges to non-existent nodes handled?
14. **Source consistency:** Is the source mutated concurrently while the snapshot is being built?
15. **Ownership:** Who has permission to mutate the builder, and when does freezing occur?
16. **Publication:** Is the snapshot published after construction completes and via an appropriate synchronization channel?
17. **Versions:** Does a new version alter an old version? Is structural sharing safe?
18. **Retention:** Are old roots still held in caches/history/tasks?
19. **External state:** Are Paths, URLs, or DB IDs being confused with snapshots of external resources?
20. **Pure core:** Do functions over immutable values avoid hidden dependencies and side effects?
21. **Failure:** Do validation, overflow, and nulls have clear error contracts?
22. **Tests:** Have you mutated inputs, getter outputs, nested payloads, and compared before/after snapshots?
23. **Performance:** Do you need to deep-copy payloads or only copy structural collections?
24. **Abstraction:** Can small, clear immutable value objects be created instead of a generic deep clone?

## 50. Summary

**Shallow immutability** protects fields or structures at one layer, yet **does not automatically protect objects reachable through references**. In Java, `final` locks reference reassignment; `record` has final component fields; `Collections.unmodifiableList` only creates a view disallowing modification through the wrapper; `List.copyOf` creates a structural snapshot. None of these automatically **deep-copies or freezes** `StringBuilder`s, arrays, or mutable DTOs inside.

**Deep immutability is a contract over the entire value represented by an object graph.** We build that contract with truly immutable value objects, defensive copies at ingress/egress boundaries, constructors/factories guarding invariants, clear ownership, and designs that do not leak mutable aliases. For graphs with multiple parents or cycles, identity and reachability matter; a model of **immutable nodes + edge IDs** can represent circular relationships without requiring final objects to reference one another in cycles.

In functional programming thinking, deep immutability makes transformations **easier to reason about, test, compose, and share safely**. However, it does not eliminate the need to manage I/O, safe publication, transactions, errors, or memory budgets. **Deeply immutable does not mean deep copy:** when nodes are already immutable, multiple versions can share them via *structural sharing*. Good design chooses **the right depth, the right value boundaries, and the right ownership**, so correctness is protected while performance remains suited to the problem.

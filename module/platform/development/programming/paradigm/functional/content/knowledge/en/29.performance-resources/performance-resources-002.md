# Structural Sharing and the Cost of Retaining Multiple Data Versions

In functional programming, instead of mutating an existing data structure, we often create a **new version** and keep the old version intact. This idea helps control side effects, support undo/redo, create snapshots, and allow multiple parts of a program to read the same data without worrying that an in-place modification will change the results. However, if every modification **copies the entire** list, tree, or map, memory and time can grow rapidly.

**Structural sharing** partially solves this problem: **the new version reuses the unchanged immutable parts of the old version**, creating new nodes only for the parts that need to change. Structures such as immutable linked lists, trees updated via *path copying*, persistent vectors, or persistent maps can share large amounts of data across many versions.

However, "sharing exists" does not mean "nearly zero memory cost". If many version roots are retained, old nodes that are still reachable **cannot be reclaimed**. Accessing many small nodes can also reduce cache locality, increase object counts, and put pressure on the garbage collector. This lesson focuses on these **practical trade-offs**.

This lesson belongs to the **Performance and Resources** chapter of the **FUNCTIONAL_PROGRAMMING** module. We connect immutable data, pure functions, reasoning about side effects, and persistent data structures with time cost, memory, resource lifecycle, and concurrency capabilities.

> **Scope:** Examples use Java 17 or later to illustrate with `record` and `sealed interface`. Some structures are simplified to explain mechanisms and are **not optimal production implementations**. Complexity estimates always carry conditions; do not assume every binary tree is balanced or every sharing operation is \(O(1)\).

## 1. Learning Objectives

After this lesson, you can:

1. Explain what a **persistent data structure** is and why "persistent" in this context **does not mean automatically saved to disk**.
2. Distinguish **aliasing**, **shallow copy**, **full copy**, **structural sharing**, **copy-on-write**, and **deep immutability**.
3. Write Java examples of a **tail-sharing immutable list** and a **path-copying search tree**.
4. Estimate version creation cost in terms of size \(n\), version count \(m\), tree height \(h\), and number of changed nodes.
5. Understand the principles of wide-branching persistent vectors, trie/hash-based persistent maps, and the conditions that make sharing inefficient.
6. Explain **reachability**, root lifetime, and the cost of retaining undo history, caches, or snapshots.
7. Recognize differences between `List.copyOf`, `Collections.unmodifiableList`, `subList`, and a true persistent collection.
8. Leverage structural sharing for concurrent read snapshots while avoiding mutable aliases and side effects in retryable update operations.
9. Design benchmarks/tests that protect **old version values**, allocation volume, retained memory, and real performance requirements.

## 2. "Persistent" Means Old Versions Remain Usable

A **persistent** data structure allows update operations to produce a new structure **without destroying the ability to use previous versions**.

~~~text
Version v0: [A, B, C]
Operation: replace B with X

Version v0: [A, B, C]  (still readable)
Version v1: [A, X, C]  (new value)
~~~

This differs from in-place mutation:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> current = new ArrayList<>(List.of("A", "B", "C"));
List<String> old = current; // Two names pointing to the same object.

current.set(1, "X");

System.out.println(old);     // [A, X, C]
System.out.println(current); // [A, X, C]
~~~

Here `old` **is not a snapshot**. It is merely an **alias** (another reference) to the mutable object being modified.

A persistent data structure must ensure the logical value of the old version remains stable after creating the new version. That property is useful for reasoning such as:

\[
\operatorname{update}(v_0,\Delta)=v_1,\qquad
\operatorname{observe}(v_0)\text{ does not change}.
\]

### Do Not Confuse Persistence with Storage Durability

| Term | Meaning |
|---|---|
| **Persistent data structure** | Old version remains usable after an update operation |
| **Durable storage / persistence layer** | Data is persisted across program shutdowns/restarts, depending on storage contract |
| **Snapshot** | A state observed at a defined logical point in time |
| **Version history** | Set of roots or metadata allowing return to multiple states |

Keeping the root of a persistent tree in RAM **does not automatically write it to a database**. Conversely, a database can retain many historical records without sharing nodes in RAM the way a persistent tree does.

## 3. Three Update Strategies: In-Place Mutation, Full Copy, Sharing

Suppose a list has \(n\) elements and we need to replace exactly one element:

| Strategy | Old Version Intact? | Typical Work | Characteristics |
|---|---|---|---|
| **In-place mutation** | No, if keeping only the same object | Can be \(O(1)\) for indexed array access | Few allocations, but must manage aliases and concurrency |
| **Full copy then mutate** | Yes, when elements/inputs are properly protected | \(O(n)\) copying references/elements | Simple, cost grows with size |
| **Structural sharing** | Yes, if shared nodes are genuinely immutable | Depends on structure and number of nodes to replace | Saves unchanged parts but adds indirection and metadata |

~~~text
Without sharing:
v0 -> [A][B][C][D][E]
v1 -> [A][B][X][D][E]  (reallocate entire structure)

With sharing (illustrating DAG relationship):
v0 -> root0 --- A/B part
             \-- C/D/E part
v1 -> root1 --- A/B part (shared)
             \-- X/D/E part (only one new path)
~~~

**Exact cost does not come from the word "immutable".** It depends on data representation, operation type, tree balance/structure, element size, and number of retained versions.

## 4. Structural Sharing Is a Reference Graph

An immutable structure can be viewed as a **graph of nodes**. Different versions hold different **roots**, yet multiple roots can lead to the same underlying nodes.

~~~mermaid
flowchart TB
    V0["Version v0"] --> R0["Old root"]
    V1["Version v1"] --> R1["New root"]
    R0 --> L0["Old left branch"]
    R1 --> L1["New left branch"]
    R0 --> SH["Immutable right branch"]
    R1 --> SH
    L0 --> LEAF0["Value B"]
    L1 --> LEAF1["Value X"]
~~~

In the diagram, there is only **one instance** of the **right branch**, yet both versions use it. This is safe when:

1. Shared nodes **cannot be mutated** after publication.
2. Component values do not contain mutable aliases that alter snapshot meaning.
3. The process of creating a new version does not mutate nodes belonging to the old version.

The key concept is the **graph reachable from a root** (*reachability*), not how many Java variables name the data.

## 5. Why Is Sharing Immutable Nodes Safer Than Sharing Mutable Objects?

Two versions pointing to an **immutable** node cause no conflict:

~~~java
record Note(String text) {}

Note shared = new Note("Unchanged");
Note leftVersion = shared;
Note rightVersion = shared;

System.out.println(leftVersion == rightVersion); // true
~~~

Because `String` is immutable and this record has no path to mutate `text`, both names observe a stable value.

Conversely:

~~~java
import java.util.ArrayList;
import java.util.List;

record BadNote(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("A"));
BadNote oldVersion = new BadNote(tags);
BadNote newVersion = new BadNote(tags);

tags.add("B");

System.out.println(oldVersion.tags()); // [A, B]
System.out.println(newVersion.tags()); // [A, B]
~~~

A record only makes **the field reference non-reassignable**, rather than freezing the referenced `ArrayList` object. Sharing a mutable object can break both snapshots.

**Rule:** Persistent structural sharing is only reliable when **all shared parts have appropriate immutability semantics**.

## 6. Simplest Example: Tail-Sharing Immutable List

An immutable linked list can be represented by two cases: empty (`Nil`) and an element with a tail (`Cons`).

~~~java
import java.util.Objects;

public final class PersistentConsDemo {
    private PersistentConsDemo() {}

    sealed interface PList<T> permits Nil, Cons {}

    record Nil<T>() implements PList<T> {}

    record Cons<T>(T head, PList<T> tail) implements PList<T> {
        Cons {
            Objects.requireNonNull(head, "head");
            Objects.requireNonNull(tail, "tail");
        }
    }

    static <T> Cons<T> prepend(T head, PList<T> tail) {
        return new Cons<>(head, tail);
    }

    public static void main(String[] args) {
        PList<String> v0 = new Nil<>();
        Cons<String> v1 = prepend("A", v0); // [A]
        Cons<String> v2 = prepend("B", v1); // [B, A]
        Cons<String> v3 = prepend("C", v1); // [C, A]

        System.out.println(v2.head());       // B
        System.out.println(v3.head());       // C
        System.out.println(v2.tail() == v1); // true
        System.out.println(v3.tail() == v1); // true
    }
}
~~~

Here:

- `v1` represents `[A]`.
- `v2` prepends `B` at the head while **reusing `v1` as its tail**.
- `v3` creates another branch from `v1`, without mutating `v1` or `v2`.
- Each `prepend` allocates exactly one new `Cons`, without needing to copy the entire tail.

~~~text
v2 ──> [B] ──┐
             ├──> [A] ──> Nil
v3 ──> [C] ──┘      ^
                    |
                   v1
~~~

In this example, `head` is an immutable `String`. If elements are mutable objects, sharing an immutable list **does not automatically make the elements immutable**.

## 7. Complexity of a Persistent Linked List

| Operation on `Cons` List | Typical Cost | Explanation |
|---|---:|---|
| `prepend(x, xs)` | \(O(1)\) time, \(O(1)\) new nodes | Reuses the entire tail |
| Get `head` or `tail` | \(O(1)\) | Reads fields of the first node |
| Find element at position \(i\) | \(O(i)\) | Must follow links |
| Traverse \(n\) elements | \(O(n)\) | Each node is visited |
| Append an element, keeping old structure | \(O(n)\) in simple representation | Must rebuild link chain from start to end |
| Replace element at position \(i\) | \(O(i)\) new nodes, if updated via path copying | Copies prefix up to the node to replace |

An immutable list is **very strong for prepend, tail, and tail sharing**, but is not automatically the optimal choice for random access or continuous appending.

For example, if you add \(m\) elements **to the head** of a list already having \(n\) nodes and keep all versions, the additional cost is only about \(m\) new nodes, **not \(m\cdot n\) nodes**.

However, if you continuously **append to the end** and each time must copy the entire link chain, total allocations can grow as \(O(mn+m^2)\). Therefore, **the operation** matters just as much as **the data structure name**.

## 8. Persistent Lists Do Not Mean Every Transformation Shares

An operation like `filter` may have to create many new nodes if removed elements are scattered. A `map` operation changing the value of **every element** may leave nothing suitable to share.

~~~text
v0: [A, B, C, D, E]
v1: [A, X, C, D, E]  -> can share segment [C,D,E].

map each element via f:
v2: [f(A), f(B), f(C), f(D), f(E)]
-> May need to create new data/nodes for almost all elements.
~~~

Do not turn "persistent" into a promise that **every update allocates only a few bytes**.

### Two Observable Outcomes

- **Sharing all unchanged nodes:** helpful when the operation affects only a small segment.
- **Preserving logical structure while creating new nodes:** may be necessary when the transformation depends on or alters many components.

We must analyze **the number of nodes actually changed** and the implementation's reference structure, rather than guessing from the fact that a method returns a new instance.

## 9. Immutable Search Tree: Path Copying

Suppose a binary search tree holds `key → value` pairs. When updating a key, we can:

1. Find the path from the root to the node containing the key.
2. Build a new node for the changed position.
3. Rebuild **the ancestor nodes along the path**, pointing to the new branch.
4. **Reuse all unchanged branches** using the exact old references.

~~~mermaid
flowchart TD
    OLD["Old root: 10"] --> OLDL["5: B"]
    OLD --> SHARED["15: C (shared)"]
    NEW["New root: 10"] --> NEWL["5: B2"]
    NEW --> SHARED
~~~

With a **balanced** tree, height \(h=O(\log n)\), so a point update of this kind can allocate \(O(\log n)\) nodes. **A simple unbalanced binary search tree** has worst case \(h=O(n)\).

## 10. Java Implementation: Path-Copying Search Tree

The following example **does not mutate old nodes**, and if the update does not change the value, it returns the original root to avoid allocation:

~~~java
import java.util.Objects;
import java.util.Optional;

public final class PersistentTreeDemo {
    private PersistentTreeDemo() {}

    record Node(int key, String value, Node left, Node right) {
        Node {
            Objects.requireNonNull(value, "value");
        }
    }

    static Node put(Node root, int key, String value) {
        Objects.requireNonNull(value, "value");

        if (root == null) {
            return new Node(key, value, null, null);
        }

        if (key == root.key()) {
            if (root.value().equals(value)) {
                return root; // No logical change.
            }
            return new Node(key, value, root.left(), root.right());
        }

        if (key < root.key()) {
            Node newLeft = put(root.left(), key, value);
            if (newLeft == root.left()) {
                return root;
            }
            return new Node(
                root.key(), root.value(), newLeft, root.right()
            );
        }

        Node newRight = put(root.right(), key, value);
        if (newRight == root.right()) {
            return root;
        }
        return new Node(
            root.key(), root.value(), root.left(), newRight
        );
    }

    static Optional<String> get(Node root, int key) {
        Node current = root;
        while (current != null) {
            if (key == current.key()) {
                return Optional.of(current.value());
            }
            current = key < current.key()
                ? current.left()
                : current.right();
        }
        return Optional.empty();
    }

    public static void main(String[] args) {
        Node v0 = null;
        Node v1 = put(v0, 10, "A");
        Node v2 = put(v1, 5, "B");
        Node v3 = put(v2, 15, "C");

        Node v4 = put(v3, 5, "B2");

        System.out.println(get(v3, 5)); // Optional[B]
        System.out.println(get(v4, 5)); // Optional[B2]
        System.out.println(v3.right() == v4.right()); // true
        System.out.println(v3.left() == v4.left());   // false
        System.out.println(v3 == v4);                 // false

        Node same = put(v4, 5, "B2");
        System.out.println(same == v4); // true, optimization of this example.
    }
}
~~~

### How Does the Old Version Remain Intact?

`put(v3, 5, "B2")` calls no setters and does not assign to `v3.left`. It builds a new node for key `5`, builds a new root for key `10`, and **reuses** node `15` on the right branch. `v3` still points to the original root.

In the example, the path to replace is 2 nodes long, so only **two nodes** need to be rebuilt. Keys and values use immutable `int`/`String`; if `value` were a mutable object, deep immutability would need further evaluation.

## 11. Invariants and Complexity of a Path-Copying Tree

Suppose:

- There are \(n\) nodes.
- Tree height is \(h\).
- Each update replaces one key or inserts one key.

With the implementation above:

- **Key lookup:** \(O(h)\) time.
- **Creating an updated version:** \(O(h)\) time, at most \(O(h+1)\) new nodes for the path.
- **Retaining an old version:** only need to keep one old root reference, i.e., \(O(1)\) root metadata (excluding the still-live content).
- **Reading old data:** traverse from the old root, independent of whether a new version has been created.

**Invariant:** for every node:

\[
\forall x\in left,\quad x.key<node.key,
\qquad
\forall y\in right,\quad y.key>node.key.
\]

When `put` preserves the invariant for subtrees and rebuilds the parent with valid links, the invariant is maintained. Because old nodes are not mutated, the old version stays intact as well.

### Limitations of the Demo Tree

If inserting ascending keys `1,2,3,...`, the tree can degenerate into a single-branch chain with \(h\approx n\). Then update cost is \(O(n)\), and deep recursion risks `StackOverflowError`.

A persistent balanced tree requires adding a balancing algorithm (AVL/red-black/treap or suitable structure), doing more work than the demo example. Only when **an \(O(\log n)\) height guarantee** exists may one claim point updates are \(O(\log n)\) in the corresponding worst case.

## 12. Estimating the Cost of Multiple Versions

Suppose the initial version has \(n\) nodes and we perform \(m\) point updates, retaining **all version roots**.

**Full-copy strategy:** if each update copies about \(n\) nodes, live nodes can be roughly:

\[
M_{\text{full}}\in\Theta(n(m+1)).
\]

**Path-copying strategy on a tree of height \(h\):** if each update only creates \(O(h)\) nodes and does not rebuild other branches, the number of **distinct** nodes that can be retained across all roots is:

\[
M_{\text{shared}}\in O(n+mh).
\]

With a tree guaranteed to be balanced, \(h=O(\log n)\), which yields:

\[
M_{\text{shared}}\in O(n+m\log n).
\]

This is an **estimate of node count** in a specific scenario, **not** actual byte size or a theorem for every persistent collection. It ignores object headers, payload sizes, arrays inside nodes, root metadata, and memory management overhead.

### Easy-to-Visualize Approximate Example

Suppose \(n=1\,000\,000\) nodes, the update path is around 20 nodes, and \(m=1\,000\) update versions:

- Full copy: could create roughly **1 billion** copied nodes/reference slots across the updates.
- Path copying: could create roughly **20,000** additional new nodes alongside the **1 million** nodes of the initial version.

The difference is huge **assuming each update only affects a single path** and all versions are retained. Do not multiply node count directly by a fixed byte size without knowing the JVM, representation, and payload objects.

## 13. Persistent Vector: Wide-Branching Tree

Linked lists allow cheap `prepend`, but index access must traverse the prefix. A **persistent vector** often uses a wide-branching tree, for example each node having up to \(b=32\) branches, to keep height small.

~~~text
Root
 ├── Node [0..31]
 │    ├── Block containing multiple elements
 │    └── ...
 ├── Node [32..63]
 └── ...

Replace element at a position:
  - Copy nodes on the path root → block containing that position.
  - Reuse all neighboring branches.
~~~

With a tree of height around \(\log_b n\):

- **Read by index:** typically \(O(\log_b n)\).
- **Persistent point update:** typically copies \(O(\log_b n)\) nodes along a path.
- **Append to end:** can have near amortized \(O(1)\) behavior for some designs with a tail buffer, or \(O(\log_b n)\) depending on variant and operation.

**Count bytes accurately:** if each node has an array holding \(b\) references, copying one node may copy that array. Update cost in terms of references is roughly \(O(b\log_b n)\) for a design copying each node in full; treating \(b\) as constant keeps it in \(O(\log_b n)\).

A wide-branching tree reduces height, but each node is larger. This is a **trade-off between access depth, node size, and cache locality**, not an ability to run in memory for free.

## 14. Persistent Map and Hash Trie

Some persistent maps use a **hash-array mapped trie (HAMT)** or a similar variant. Keys are hashed, groups of hash bits navigate through trie levels, and on update only a few nodes along the key's path are copied.

~~~text
Hash(key) -> bit groups
        root
       / |  \
   other branches (shared)
         |
   node to copy
         |
   new bucket/key
~~~

Practical properties depend on:

- **Hash quality:** collisions can increase work.
- **equals/hashCode contract:** keys must have a stable equivalence definition.
- **Branching factor per level, bitmaps, arrays, and compression:** affect allocation/copying.
- **Operations:** update, remove, bulk operations, and traversal have different costs.

Do not claim every persistent map has worst-case \(O(1)\) just because the trie is shallow on a sample dataset. There can be hash collision data, large payloads, or algorithms maintaining extra metadata.

### Mutable Keys Break Map Semantics

Even when HAMT nodes are immutable, if a mutable key changes its `hashCode`/`equals` after insertion into the map, lookups can break. **Structural immutability is not enough** when keys/values contain mutable state that can affect equality or hashing.

## 15. Full Copy in Java: Simple, Yet Carries a Cost

With `ArrayList`, one way to create a version is to copy and then mutate:

~~~java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> replaced(
    List<T> original,
    int index,
    T newValue
) {
    List<T> copy = new ArrayList<>(original);
    copy.set(index, newValue);
    return List.copyOf(copy);
}

List<String> v0 = List.of("A", "B", "C");
List<String> v1 = replaced(v0, 1, "X");

System.out.println(v0); // [A, B, C]
System.out.println(v1); // [A, X, C]
~~~

**Analysis:**

- `new ArrayList<>(original)` copies element references, typically \(O(n)\) time and memory.
- `copy.set` updates the element of the copy.
- `List.copyOf(copy)` creates an unmodifiable result, though it may require another structural copy; implementation and input conditions affect optimization.
- Values inside the `List` **are not deep-copied**.

For small lists or when only a few snapshots are needed, this style can be **clearer and fast enough** compared to introducing a complex persistent vector. Choose structures based on operations and real measurements, not on a slogan like "copying is bad".

## 16. Distinguishing Three Easily Confused List APIs

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> liveView =
    Collections.unmodifiableList(source);

List<String> snapshot = List.copyOf(source);

source.set(0, "X");

System.out.println(liveView); // [X, B]
System.out.println(snapshot); // [A, B]
~~~

| API/Strategy | Allows Mutation via Returned Reference? | Detaches from Structural Mutation of Source? | Persistent Sharing? |
|---|---|---|---|
| `Collections.unmodifiableList(source)` | Not via wrapper | **No**: it is a view of the backing list | Not a persistent structure |
| `List.copyOf(source)` | No | Structurally yes when mutable source is copied | No path-copying guarantee across versions |
| `List.of(...)` | No | Creates an unmodifiable list from elements | Not a persistent update API |
| `Stream.toList()` | No (Java 16+) | Returns a result list from a pipeline | No guarantee that versions share nodes |
| Specialized persistent vector/map | Depends on contract; usually immutable | Yes when elements and nodes are immutable | Can use path copying and sharing |

`List.copyOf` may also **not create a new copy when the input is already an unmodifiable list**, depending on conditions and implementation. Therefore, do not use `v1 != v2` as proof that `copyOf` did or did not allocate.

All lists above still require checking **element immutability**. A list that cannot `add` yet holds mutable objects still allows element state to be changed from elsewhere.

## 17. subList: A Small View Can Retain a Large Source

`List.subList(from, to)` typically creates a **view** over a slice of the original list, not a separate copy. With `ArrayList`, the sublist still references the backing list/array.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> huge = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    huge.add("item-" + i);
}

List<String> view = huge.subList(10, 11);
List<String> detached = List.copyOf(view);
~~~

If a cache retains only `view` and you drop the `huge` variable, **the backing list can still be retained in memory** because `view` references it. `detached` is a structurally small snapshot; if only `detached` is kept and no other roots point to `huge`, the large backing array can become unreachable.

**Caution:** `subList` usually requires the backing list not to be structurally modified outside the view in ways that break the contract. It is **not** a tool for creating immutable snapshots.

This is a form of **retaining resources longer than expected due to a small reference**, closely related to version history holding old roots.

## 18. Is Copy-on-Write the Same as Structural Sharing?

**Copy-on-write (COW)** is a strategy that defers copying until a write occurs. It takes several forms:

- Copying **the entire array** upon modification (e.g., the model of some collections serving read-heavy/write-rare workloads).
- Copying **a node or path** in an immutable structure.
- Copying a region/buffer when ownership is no longer exclusive.

**Persistent structural sharing** emphasizes keeping **multiple concurrently readable versions**, with immutable parts able to be shared.

The two ideas **overlap** but are not identical:

~~~text
Full-array copy-on-write:
v0 -> array0 [A,B,C,D]
v1 -> array1 [A,X,C,D]  (copies entire array)

Persistent path copying:
v0 -> root0 -> branches
v1 -> root1 -> one new path + old branches
~~~

For example, `CopyOnWriteArrayList` suits some **read-heavy, write-rare** workloads, because each modification can copy the underlying array. It gives snapshot-style iteration per the API contract, but does not mean each update automatically achieves \(O(\log n)\) like a balanced persistent tree.

## 19. Deep Immutability and Defensive Copying

Suppose a new version only replaces one tree node, yet every node shares the same mutable `List<String>`:

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeDocument(String id, List<String> lines) {}

List<String> lines = new ArrayList<>(List.of("A"));
UnsafeDocument v0 = new UnsafeDocument("doc", lines);
UnsafeDocument v1 = new UnsafeDocument("doc", lines);

lines.add("B");

System.out.println(v0.lines()); // [A, B]
System.out.println(v1.lines()); // [A, B]
~~~

Creating a new record does not guarantee a logical snapshot. This can be fixed:

~~~java
import java.util.Objects;

record Document(String id, List<String> lines) {
    Document {
        Objects.requireNonNull(id, "id");
        lines = List.copyOf(
            Objects.requireNonNull(lines, "lines")
        );
    }
}
~~~

Because `String` is immutable, `Document` above has a stable content structure (assuming non-null ID/lines). However:

~~~java
record MutableItem(StringBuilder content) {}
~~~

`StringBuilder` remains mutable even inside a record. If versions share it, mutating the content affects everywhere. You need to convert it to `String`, deep-copy the object, or apply a proper ownership/freeze protocol.

**Performance and correctness must be balanced:** deep-copying every element can defeat the advantage of structural sharing; it is better to **design genuinely immutable value objects** to allow safe sharing.

## 20. Versions Are Roots; Roots Determine Data Lifetime

A persistent structure does not retain all versions on its own. **The application** decides which roots remain reachable.

~~~text
history -> [root0, root1, root2, root3]
current ----------------------> root3

Nodes reachable from any root
are still considered in use.
~~~

If you delete the reference to `root0`, yet another cache, closure, listener, or snapshot still holds it, nodes specific to that version may **still not be reclaimed**.

If there are no remaining strong references to a node and it is not reachable from other roots, **the garbage collector can free it**. Reclamation does not necessarily happen at the exact moment a variable leaves scope.

Distinguish:

- **Allocated bytes:** total bytes ever allocated across updates.
- **Live/retained bytes:** bytes still reachable from current roots.
- **Peak heap:** highest heap level during the measurement window, possibly including objects not yet GC'd.
- **GC pressure:** cost of collecting temporary nodes and discarded versions.

Structural sharing can help reduce **retained memory** when keeping many versions and each update is small, but updates still allocate; GC and caches do not disappear on their own.

## 21. Retaining Versions for Undo/Redo Is Resource Management

Suppose a document editor saves a new root after every user edit. If every root is kept forever, history grows over time and **every node still reachable from any root** can remain alive.

~~~text
Edit 1 -> root1
Edit 2 -> root2
Edit 3 -> root3
...
Edit m -> rootm

history holds root1..rootm:
    nodes reachable through any root remain alive.
~~~

Retaining multiple versions is useful for:

- Undo/redo without recomputing the entire state.
- Reading a stable snapshot while a writer creates a new version.
- Comparing versions, generating revision-based reports, trying a branch of changes.

In return, the system needs a clear **retention** policy:

- How many versions at most, and for how long?
- Which versions are currently **pinned** by requests or users?
- Does history belong in RAM or must it be durably persisted to storage?
- When a user creates a new branch after undo, how is the old redo branch handled?
- Under high update rates, what are the heap and allocation budgets?

A list of roots that is small in reference bytes **can indirectly retain a huge node graph**. Do not assume "storing just a few references" means near-zero memory.

## 22. Bounded History: Limiting the Number of Roots

Example managing the number of version roots with a deque, independent of whether the content is a tree or vector:

~~~java
import java.util.ArrayDeque;
import java.util.Objects;

final class BoundedHistory<T> {
    private final int limit;
    private final ArrayDeque<T> roots = new ArrayDeque<>();

    BoundedHistory(int limit) {
        if (limit < 1) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.limit = limit;
    }

    void remember(T root) {
        roots.addLast(Objects.requireNonNull(root, "root"));
        while (roots.size() > limit) {
            roots.removeFirst();
        }
    }

    T latest() {
        return roots.getLast();
    }

    int retainedVersionCount() {
        return roots.size();
    }
}
~~~

An application can store a non-null `Version(revision, root)` object, even when the corresponding tree is empty. When `removeFirst` drops a root:

1. Nodes still shared by other roots **stay alive**.
2. Nodes no longer reachable from any strong root become **eligible** for GC reclamation.
3. There is **no guarantee** nodes are freed at the instant the reference is dropped.

`BoundedHistory` is an example that is **not thread-safe with multiple writers**; it needs a single owner or synchronization mechanism if shared.

### Root Limit Differs from Byte Limit

Two versions can differ by just one node or by nearly every node. Keeping at most 50 roots **does not** automatically guarantee consuming under 50 MB. You must monitor retained heap, payloads, and versions held by requests/caches outside history.

## 23. Undo/Redo Can Branch

A persistent history does not have to be linear:

~~~text
             v0
              |
             v1
            /  \
          v2    v3
          |
          v4
~~~

From `v1`, edit A creates `v2`; edit B creates `v3`. The two branches can share many nodes of `v1`.

**However**:

- Sharing nodes **does not automatically resolve conflicts** when merging two changes to the same key.
- RAM snapshots do not snapshot external state such as files, HTTP responses, or database transactions.
- Undoing in-RAM data **does not automatically undo** a sent email or a collected payment.
- Dropping a version branch can free nodes specific to that branch, while shared branches remain retained.

Structural sharing supports **data history**, and does not replace transactions, event sourcing, or I/O compensation policies.

## 24. Places That Unintentionally Pin Old Versions

Even when an application only publishes the latest root, old versions can stay alive via:

- Undo history or caches without eviction.
- Closures, listeners, or callbacks holding an old root.
- Long-running requests reading a snapshot.
- Incomplete task queues/`CompletableFuture`s.
- Thread-locals or very long-lived service state.
- `subList`/views holding a large backing collection.
- A small root referencing a large payload or object graph.

~~~java
import java.util.function.Supplier;

// Illustrates a closure holding a reference beyond the call scope:
final Object capturedSnapshot = new Object();
Supplier<Object> referenceHolder = () -> capturedSnapshot;
~~~

In a real application, `capturedSnapshot` could be a persistent root with millions of nodes. A local variable leaving scope does not prove the graph is no longer reachable if a closure stays alive.

When retention is suspected, find **GC roots and reference paths** to nodes, rather than just counting objects:

- Who is holding the old roots?
- Which root keeps shared branches alive?
- Which payloads are much larger than the linking nodes?
- Which caches or tasks retain versions beyond their needed lifetime?

The **retained size** of a root can be vastly larger than the **shallow size** of the root object itself. Heap dumps, JFR, and heap profiling tools can help answer these questions.

## 25. Structural Sharing Helps Concurrent Read Snapshots

A major benefit of persistent immutable data is that **multiple readers can hold different snapshots without locking each read operation**, when shared nodes are truly immutable and safely published.

~~~text
Reader A -> root v3 ----------> immutable nodes
Reader B -> root v3 ----------> immutable nodes
Writer   -> creates root v4 from v3 (does not mutate root v3)
Writer   -> publishes root v4
Reader C -> root v4
~~~

Reader A, having obtained `v3`, can continue using that version even after the writer publishes `v4`.

Two **separate** conditions:

1. **Immutability:** no mutable node/element is modified through an alias.
2. **Safe publication:** the root is shared using a mechanism compliant with the Java Memory Model.

`record` and `final` provide guarantees about properly initialized fields, but do not turn a plain variable written/read across multiple threads into a synchronization mechanism. One option is `AtomicReference<Root>`.

## 26. AtomicReference: Publishing a New Root

The following snippet is placed **inside `PersistentTreeDemo` from Section 10**, so it can call `Node`, `put`, and `get` directly:

~~~java
import java.util.concurrent.atomic.AtomicReference;

Node initial = put(put(put(null, 10, "A"), 5, "B"), 15, "C");
AtomicReference<Node> current = new AtomicReference<>(initial);

// Reader gets a consistent snapshot:
Node snapshot = current.get();

// Writer creates a new root and publishes atomically:
current.updateAndGet(root -> put(root, 5, "B2"));

System.out.println(get(snapshot, 5));      // Optional[B]
System.out.println(get(current.get(), 5)); // Optional[B2]
~~~

`put` only builds new nodes and does not mutate the old root. `AtomicReference` provides reference read and update operations with appropriate synchronization semantics. A reader holding local `snapshot` can read the old version; while a writer performs an update, shared nodes remain stable.

**Do not automatically infer** that two writers modifying the same key already have a conflict resolution policy, that other I/O effects become atomic, or that the system runs faster than a lock-based design.

### Placing Root and Revision in the Same Object

~~~java
record Version(long revision, PersistentTreeDemo.Node root) {}

AtomicReference<Version> state =
    new AtomicReference<>(new Version(1L, initial));

state.updateAndGet(previous -> new Version(
    Math.addExact(previous.revision(), 1L),
    PersistentTreeDemo.put(previous.root(), 5, "B3")
));
~~~

The new version has both root and revision published together through the reference. Behavior on revision overflow and policy for multiple contending writers must be defined.

## 27. CAS Retry Pitfall: Update Functions Can Re-Run

`AtomicReference.updateAndGet` can call the update function **multiple times** when contention causes CAS to fail.

~~~java
// DO NOT DO THIS:
// current.updateAndGet(oldRoot -> {
//     paymentGateway.charge(); // May be called again!
//     return put(oldRoot, 5, "B2");
// });
~~~

Safe design:

- The CAS callback computes the candidate new root using a **pure function** or unobservable local mutation.
- Do not send emails, charge money, or write to a DB **inside** a retryable callback.
- After the update succeeds, the orchestration layer handles effects under a separate protocol.
- If exactly-once/idempotency is needed, use appropriate transactions/outbox/idempotency keys; in-RAM data CAS **does not guarantee I/O exactly-once**.

This is where pure functions and structural sharing naturally cooperate: recomputing a new root does not corrupt old versions or repeat side effects.

## 28. Lazy Computation Differs from Persistence

Streams and lazy evaluation **defer processing**; they do not automatically create multiple versions of a persistent collection:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> source = List.of(1, 2, 3);

Stream<Integer> pipeline = source.stream()
    .map(n -> n * 2);

List<Integer> realized = pipeline.toList();

System.out.println(realized); // [2, 4, 6]
~~~

| Aspect | Lazy Pipeline/Stream | Persistent Structure |
|---|---|---|
| Primary concern | **When** computation occurs | **Which version** and structural parts are shared |
| Result | Usually materialized only when terminal runs | Each update creates a new root |
| Reuse | Standard Stream is consumed once | Old versions can still be read again |
| Cross-version sharing | Not an API guarantee | Usually an implementation strategy |
| Retention risk | Closures/lazy sources hold references, I/O handles | Roots/history hold nodes and payloads |

A lazy pipeline can also retain a source or resource longer than expected. With `Files.lines`, `try-with-resources` must still be used for proper lifecycle. **Lazy does not mean persistent**, nor does it automatically guarantee low memory usage.

## 29. Local Mutable Builders Can Coexist with Functional Style

If one million new elements must be ingested and only **one final immutable result** is needed, creating one million persistent versions can produce unnecessary intermediate objects.

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalizeBatch(List<String> input) {
    List<String> builder = new ArrayList<>(input.size());

    for (String item : input) {
        builder.add(item.trim());
    }

    return List.copyOf(builder);
}
~~~

`builder` is mutable **only within function scope**, never exposed to the caller. When the input is stable and normalization is pure, the entire function can be reasoned about as a pure data transformation.

Some persistent libraries offer **transient/builder APIs** to optimize batch updates: holding mutable ownership during construction, then **freezing** into an immutable version. You must follow the library's contract, ensuring no mutable reference remains able to access published nodes.

**Takeaway:** there is no need to forbid local mutation. What matters is the immutability boundary and ownership after creating the final version.

## 30. Workload Determines the Benefit of Structural Sharing

~~~text
Workload A: 10 million elements, each version modifies one key.
  -> Structural sharing is usually beneficial.

Workload B: 1,000 elements, each time replacing all elements.
  -> Little unchanged data; a full rebuild may be simpler.

Workload C: 100,000 elements, retaining only 2 versions.
  -> Full copy may be acceptable; measure it.

Workload D: 100,000 elements, retaining 100,000 historical roots.
  -> Requires strict retention/GC/storage strategy.
~~~

If \(k\) updates need to be made to the same final version, calling `put` sequentially can rebuild **overlapping** paths. Bulk updates or transient builders can reduce repeated copying work if the implementation supports them.

Important variables:

- \(n\): number of elements/nodes.
- \(m\): number of retained versions.
- \(k\): number of changes in one version/batch.
- \(h\): tree height and balance level.
- \(b\): branching factor/node size.
- \(p\): size, immutability, and shareability of payloads.
- \(q\): read/write ratio and operation distribution.

No immutable structure is **always optimal** for every combination above.

## 31. Cache Locality, Pointer Chasing, and Boxing

Sharing many small nodes often adds **indirection** on reads:

~~~text
Contiguous array:
[A][B][C][D][E]  -> sequential traversal is friendly to CPU cache.

Tree / scattered node list:
root -> node -> node -> leaf
             \-> node -> leaf
~~~

Consequences can include:

- **Pointer chasing:** CPU must follow multiple references before reaching data.
- **Object header/alignment:** each separate Java node has overhead depending on JVM layout.
- **Cache misses:** nodes may reside in non-contiguous heap regions.
- **Boxing:** generic structures using `Integer` can add objects compared to `int[]`.
- **GC pressure:** many small nodes increase the number of objects to track/collect.
- **Allocation pressure:** path copying still creates new nodes on every update.

Conversely, a wide-branching persistent vector can reduce the number of levels and improve locality over a singly linked list, depending on implementation.

**Do not evaluate by Big-O alone.** Two \(O(\log n)\) structures can differ significantly in wall-clock time, allocations, cache misses, and throughput.

## 32. Node Snapshot Does Not Mean Payload Snapshot

Suppose a node holds a reference to a large payload:

~~~java
record UnsafePayload(byte[] bytes) {}

record VersionedItem(String id, UnsafePayload payload) {}
~~~

If an old version holds `VersionedItem`, the `byte[]` array can remain alive even when the new version no longer uses it. Furthermore, `UnsafePayload` **is not deeply immutable**: users can mutate the array contents via `bytes()`, changing data across every version that shares it.

A pattern protecting via copying:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class SafePayload {
    private final byte[] bytes;

    SafePayload(byte[] input) {
        Objects.requireNonNull(input, "input");
        this.bytes = Arrays.copyOf(input, input.length);
    }

    byte[] copyBytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }

    int size() {
        return bytes.length;
    }
}
~~~

This solution pays the copy cost **when ingesting and exporting the array**. For large payloads that truly need sharing, one can design an immutable abstraction with clearer ownership/freezing.

Before deciding, ask:

1. Who is allowed to mutate bytes?
2. Does any API leak mutable references?
3. How much payload does a version hold, and across which versions is payload shared?
4. Does deep-copying every payload defeat the benefit of structural sharing?
5. Is it really necessary to keep old payloads in RAM, or only references to separately managed storage?

**Structural sharing of nodes does not automatically solve ownership of the elements nodes contain.**

## 33. Diffing Two Versions via Identity of Immutable Branches

When two versions share the exact same subtree, a diff algorithm can skip that subtree:

~~~java
// Conceptual example, with immutable Node and path copying:
// if (oldSubtree == newSubtree) {
//     return; // This branch is the same object; no changes.
// }
// If different references, continue comparing keys, values, and children.
~~~

Conditions for using this shortcut:

- Nodes and payloads **are not mutated** after publication.
- Structural sharing is preserved during updates.
- `==` is only a way to **recognize branches that are definitely identical**.

**The converse is false:** `oldSubtree != newSubtree` does not prove the data differs, because two nodes could be equal copies by value.

Identity-based diffing can be very effective when updates change only a few paths, supporting incremental computation and caching. However, one should not rely on **reference identity** as a universal correctness rule across all persistent libraries.

## 34. Measuring Both Time and Memory Under Two Scenarios

When choosing between full copy and structural sharing, measurements must reflect **the exact same data contract** and resemble the real workload:

| Metric | Meaning |
|---|---|
| **Update latency** | How much time does one change/batch take? |
| **Read latency** | Are key lookup/index access and sequential traversal fast? |
| **Allocation rate** | How many bytes per second are allocated? |
| **Live/retained heap** | How much reachable data does holding \(m\) roots occupy? |
| **Peak heap** | Is there a phase simultaneously holding very large old and new versions? |
| **GC pause/CPU** | How many nodes must the garbage collector process? |
| **Undo/redo/diff cost** | How much do operations utilizing version history benefit? |
| **CAS contention** | Do multiple writers cause retries and discarded candidate allocations? |

### Scenario A: Retaining Only the Latest Version

Perform \(m\) updates, dropping the previous root after each update. Old nodes not shared by the new root can become unreachable and get GC'd. **Live heap cost** differs from retaining all versions, even though total allocations may still be high.

### Scenario B: Retaining Full History

Keep all \(m\) roots alive simultaneously and measure retained heap, not just update time. This is where structural sharing typically shows the clearest advantage if each update changes little data.

### Tools and Measurement Discipline

- Use **JMH** for microbenchmarks with warm-up; avoid concluding from a single `System.nanoTime()`.
- Use **JFR/GC profiler/heap dumps** for allocation, retained size, and GC.
- Test multiple \(n,m,k\), read-write ratios, key distributions, and contention levels.
- Force the benchmark **to consume results** to prevent the JIT from eliminating unobservable computations.
- Compare implementations with **the same snapshot and immutability semantics**; do not compare a mutable version that leaks aliases against a fully protected version and attribute the entire difference to structural sharing.

Do not estimate a node's byte size by field count alone: object headers, padding, compressed references, and JVM layout can vary.

## 35. Case Study: Multi-Version Application Configuration

A system requires:

1. Each request reads a **stable configuration throughout its processing duration**.
2. An admin updates a key without mutating data old requests are reading.
3. Retain a number of revisions for rollback.
4. Do not retain infinite revisions in RAM.

A possible design:

~~~text
Admin takes root v12
    -> creates v13 using pure update function
    -> validates invariant of v13
    -> publishes v13 via AtomicReference
    -> stores v13 in history per bounded policy

Request R1 already holding root v12 -> reads consistently per v12.
Request R2 starting after publication -> receives root v13.
~~~

### Revision Model

The snippet below uses `PersistentTreeDemo` from Section 10; `initial` is initialized as in Section 26:

~~~java
record ConfigVersion(long number, PersistentTreeDemo.Node root) {}

java.util.concurrent.atomic.AtomicReference<ConfigVersion> published =
    new java.util.concurrent.atomic.AtomicReference<>(
        new ConfigVersion(12L, initial)
    );

ConfigVersion snapshot = published.get();

published.updateAndGet(previous -> new ConfigVersion(
    Math.addExact(previous.number(), 1L),
    PersistentTreeDemo.put(
        previous.root(), 5, "new-config"
    )
));

System.out.println(
    PersistentTreeDemo.get(snapshot.root(), 5)
); // Reads value belonging to revision 12.
~~~

The example assumes types are in the same package or appropriate access scope.

### Constraints Needed in Production

- **Read the root once at the start of the request.** Calling `published.get()` before each field may read two fields from two different revisions.
- **Validate before publishing**, never exposing a half-built structure.
- **Define a conflict policy** when two admins update the same key.
- **Limit retention** and identify which tasks are allowed to pin snapshots.
- **Synchronize published + history** if a consistent transactional state across both is needed: two separate containers do not automatically form one transaction.
- **Persist durably** if survival across restarts is needed; publishing a root in RAM does not automatically update DB/disk.
- **Monitor failed CAS/retries**, because contention can create many unpublished candidate roots.

A single-process immutable snapshot does not replace **distributed** consistency, auditing, or transactions on external resources.

## 36. Calculation Example: 10,000 Versions

Suppose an ideally balanced tree has about \(n=65\,536\) nodes, and each update replaces one key. Binary height is approximately:

\[
h\approx\log_2(65\,536)=16.
\]

Retaining \(m=10\,000\) updated versions alongside the original version:

**Full copy every time:**

\[
\text{copied nodes approx. }
65\,536\times10\,000
=655\,360\,000.
\]

**Path copying every time:**

\[
\text{new nodes approx. }
16\times10\,000=160\,000,
\]

plus about 65,536 initial nodes and 10,001 roots/metadata.

These numbers are **idealized**: they do not include balancing, payload size, metadata, node arrays, same-key updates, evicted versions, or GC. They illustrate **allocation disparity**, not an exact byte memory forecast.

### When the Conclusion Can Reverse

With 200 elements, retaining only 2 versions, and reading sequentially millions of times, a contiguous array or `ArrayList` with one copy **can be easier to read and faster** than many persistent nodes.

**Simplicity and data locality are also benefits worth measuring**; do not optimize for many versions that the application does not actually need.

## 37. Trade-off Matrix

| Goal | Full Copy | Persistent Structural Sharing |
|---|---|---|
| Easy-to-understand implementation | Usually simple | Needs appropriate structure/algorithms |
| Updating one key in large structure | Can be \(O(n)\) | Can be \(O(\log n)\) with balanced tree |
| Retaining many near-identical versions | Costs many copies | Usually saves nodes |
| Sequential access | Arrays/lists can have good cache locality | May have much indirection |
| Index access | Array \(O(1)\) | Structure-dependent; trie-based vectors are typically shallow |
| Small object count | Can be few objects if using arrays | Can have many nodes and metadata |
| Snapshots across readers | Safe if copies and payloads are stable | Advantageous with immutable nodes and safe publication |
| Undo/redo | Retain multiple copies | Retain roots and share branches |
| Large bulk update | Single build/copy can be good | Needs batch/transient to avoid repeated copying |
| Memory management | Easy to estimate per copy | Depends on DAG, history, and payloads |

**Simplicity is also a resource.** A low-bug, fast-enough, easily testable implementation can be preferable to a complex persistent structure that delivers no practical benefit.

## 38. Property Testing of Immutable Versions

For the operation:

\[
v_1=\operatorname{update}(v_0,k,x),
\]

we want:

1. **Old version preservation:** `get(v0,k)` is unchanged after update.
2. **New value correctness:** `get(v1,k)==x` when the update is valid.
3. **Other keys preserved:** for `j != k`, `get(v1,j)==get(v0,j)`.
4. **Repeatability:** same input and update produce the same logical result.
5. **No-op update:** updating with the existing value preserves the result.
6. **Structural sharing (implementation-specific):** unchanged branches may keep old references.

~~~java
// Placed in PersistentTreeDemo, using Node/put/get from Section 10.
static void verifyUpdate() {
    Node oldRoot = put(
        put(put(null, 10, "A"), 5, "B"),
        15, "C"
    );

    Node newRoot = put(oldRoot, 5, "B2");

    assert get(oldRoot, 5).orElseThrow().equals("B");
    assert get(newRoot, 5).orElseThrow().equals("B2");
    assert get(oldRoot, 15).equals(get(newRoot, 15));
    assert oldRoot.right() == newRoot.right();
    assert oldRoot.left() != newRoot.left();
    assert put(newRoot, 5, "B2") == newRoot;
}
~~~

The two `==` checks in the example are commitments of the **path-copying implementation we control**, not a rule forcing every persistent library to share in the exact same way.

### Property-Based Testing Across Multiple Versions

Generate a sequence of updates \((k_1,x_1),\ldots,(k_m,x_m)\), keeping all roots:

~~~text
v0
v1 = put(v0, k1, x1)
v2 = put(v1, k2, x2)
...
vm = put(vm-1, km, xm)
~~~

For each \(v_i\), compare contents against an independent **reference model**, such as a `HashMap` copied and updated at each step. Do not use `put` itself as both implementation and oracle.

Also generate:

- Empty tree, single key, many keys, new keys.
- Updating the same key multiple times.
- Updates that do not change the value.
- Negative/positive keys and min/max `int`.
- Sorted ascending key sequences causing unbalanced demo trees.
- Mutable payloads intentionally mutated to test invariant boundaries.

## 39. Memory Testing Differs from Value Testing

Property tests confirming data correctness **do not prove the structure saves memory**.

To verify retention:

1. Retain \(m\) roots and measure live heap after a steady-state run.
2. Retain only the latest root, letting old versions become unreachable per design, and measure again.
3. Compare with/without undo history.
4. Test caches/requests pinning snapshots for long durations.
5. Measure allocation rate, GC activity, and peak heap.
6. Include large payloads in the workload, not just nodes holding small integers.

Do not rely on a single `System.gc()` call and a single measurement to conclude a leak: GC has no contract to reclaim immediately when called.

**Semantics testing** and **resource profiling** complement each other; both are needed when introducing persistent structures into large systems.

## 40. Common Anti-Patterns

| Anti-Pattern | Risk | Improvement |
|---|---|---|
| `old=current` then mutate `current` | Alias, not snapshot | Copy or immutable version |
| Keeping all roots unboundedly | Retained graph grows | Bounded history, eviction, monitoring |
| Assuming records make lists/arrays immutable | Mutable components still change | Value objects, defensive/deep copy |
| Treating `unmodifiableList` as a snapshot | View sees backing list changes | `List.copyOf` or persistent structure |
| Keeping tiny `subList` of huge list | View can retain backing array | Detached snapshot when needed |
| Claiming all persistent updates are \(O(1)\) | Depends on structure and operation | Analyze \(h,k,n\) |
| Assuming unbalanced BST is always \(O(\log n)\) | Can degenerate | Balance if needed |
| Mutable key in map | Hash/equality can change | Immutable keys, stable hash |
| Mutating shared node in-place | Breaks old versions | Path copying |
| I/O in CAS callback | Function may run multiple times | Separate effects and idempotency |
| Treating RAM undo as payment rollback | External I/O does not auto-revert | Transactions/compensation |
| Assuming fewer nodes is always faster | Cache misses, GC, boxing | Benchmark real workload |
| Measuring only update latency | Misses retained heap | Measure allocation and live memory |
| Deep-copying already-immutable payloads | Loses sharing benefit | Leverage safe value objects |
| Treating lazy Stream as version snapshot | Single-use, holds no persistent state | Separate laziness from persistence |

## 41. Applied Exercises

**Exercise 1 — What does persistent mean?** Why does a persistent data structure not equate to saving data to a file/database? Give a RAM-only use case.

**Exercise 2 — Alias.** With `List<String> old = current; current.set(0,"X");`, is `old` still the old version? Why?

**Exercise 3 — Full copy.** A list has \(n\) elements; each update retains the old version and runs `new ArrayList<>(previous)`. Estimate retained reference slots after \(m\) copies.

**Exercise 4 — Cons list.** Given `v1=[A]`, `v2=prepend(B,v1)`, `v3=prepend(C,v1)`. Draw the nodes and indicate the shared part. Why is prepend \(O(1)\)?

**Exercise 5 — Append.** Why can appending to the end of a singly linked immutable list require copying \(O(n)\) nodes even though prepend is only \(O(1)\)?

**Exercise 6 — Path copying.** A BST has root `10`, left `5`, right `15`. When changing the value of `5`, which nodes are recreated, and which are shared?

**Exercise 7 — Degenerate tree.** Insert keys 1..100,000 in ascending order into an unbalanced BST. What order can height and `put` cost reach?

**Exercise 8 — Version memory.** With \(n=1\,000\,000\), \(m=1\,000\), \(h=20\), compare estimated node counts of full copy and path copying when retaining all versions.

**Exercise 9 — Persistent vector.** Why does a branching factor of 32 generally produce a shallower tree than a binary tree? What does copying a 32-reference array node cost?

**Exercise 10 — Copy and view.** Distinguish `Collections.unmodifiableList(source)` from `List.copyOf(source)` when the mutable source changes.

**Exercise 11 — subList retention.** Why can keeping a single-element sublist of a very large `ArrayList` retain lots of memory? How do you detach it?

**Exercise 12 — Deep immutability.** Is `record Snapshot(List<StringBuilder> values)` safe to share across versions? Is `List.copyOf` sufficient?

**Exercise 13 — GC roots.** If root `v0` is removed from history, are all nodes of `v0` reclaimed immediately? What situations keep them alive?

**Exercise 14 — Undo/redo.** An application needs up to 50 undo steps and has long-lived requests holding snapshots. Propose a retention policy.

**Exercise 15 — CAS.** Why is `AtomicReference.updateAndGet(root -> put(root,...))` suitable for pure updates but shouldn't place payment commands in the callback?

**Exercise 16 — Request snapshot.** Why should a request needing to read two fields from one revision grab the root once instead of calling `published.get()` separately before each field?

**Exercise 17 — Lazy vs persistent.** Does `source.stream().map(f)` automatically create a persistent structure with multiple versions after `map`?

**Exercise 18 — Builder.** When ingesting one million records and needing only the final result, why can a local mutable builder make more sense than creating one million intermediate versions?

**Exercise 19 — Diff by identity.** When `oldSubtree==newSubtree` on a path-copied immutable tree, what do we know? When references differ, can we infer the data differs?

**Exercise 20 — Benchmark.** Design two benchmarks comparing full copy vs structural sharing: one retaining only the latest root, one retaining all roots. List four metrics.

### Suggested Answers

1. Persistent only requires old versions to remain readable after updates; multiple roots can reside in RAM without durable persistence.
2. No. `old` and `current` are just two aliases pointing to the same object; mutating through one name affects both.
3. Approximately \(O(mn)\) reference slots for retained copies, plus initial data; exact bytes depend on implementation.
4. `v2=[B]->v1=[A]` and `v3=[C]->v1=[A]` share tail `v1`. Prepend creates only one node pointing to the old tail.
5. Because `tail` of old nodes must not be mutated; appending to the end requires rebuilding the link chain from head to tail or choosing another structure.
6. New nodes are created for `5` and root `10`; node `15` is reused.
7. \(h=O(n)\), `put` at the end can be \(O(n)\), and deep recursion also risks stack overflow.
8. Full copy has roughly \(10^9\) copy nodes/slots; path copying has roughly \(10^6+1000\times20=1\,020\,000\) distinct nodes in the model, excluding metadata/payloads.
9. \(\log_{32} n\) is usually smaller than \(\log_2 n\); copying an array node may require copying up to 32 references per level.
10. `unmodifiableList` is a view reflecting mutations of the backing list; `List.copyOf` snapshots the structure of a mutable source. Neither deep-copies elements.
11. A sublist can retain a large backing list/array. When independence is needed, create `List.copyOf(sublist)` and drop the view.
12. No. `StringBuilder` remains mutable; `List.copyOf` only protects structure, so each element must be snapshotted into `String` or a deeply immutable object.
13. Not immediately. Nodes stay alive if reachable via other roots, caches, closures, or requests; GC reclaims them on its schedule when eligible.
14. Keep a bounded history of 50 roots for undo, manage pinned request snapshots separately, and monitor live heap and request lifetimes.
15. CAS may retry/invoke callbacks multiple times. Pure updates safely recompute the root, while payments could be duplicated even though only one CAS succeeds.
16. Calling `get()` multiple times may read two different revisions if a writer publishes in between; hold one root for consistent reads.
17. No. A Stream is a lazy pipeline, usually single-use, and makes no promise of retaining versions/structural sharing.
18. A local mutable builder can build the result once, avoiding allocating unneeded intermediate structures, then freeze safely.
19. Same reference on immutable nodes means identical branch content; different references do **not** prove different values because they could be two identical copies.
20. Compare both policies with identical inputs/updates, measuring update latency, read latency, allocation rate, retained/peak heap, GC, throughput, and contention.

## 42. Checklist for Choosing a Data Versioning Strategy

1. **Requirements:** Do we truly need to read multiple versions concurrently, or only the latest version?
2. **Primary operations:** Prepend, append, point update, bulk update, search, or sequential traversal?
3. **Structure:** Linked list, balanced tree, trie/vector, or contiguous array fits best?
4. **Complexity:** Have \(n,h,k,m\) been stated clearly instead of claiming every update is \(O(1)\)?
5. **Deep immutability:** Are shared nodes, keys, and payloads truly unmodifiable through aliases?
6. **Snapshot:** Are aliases, `unmodifiableList`, or `subList` being confused with independent snapshots?
7. **Ownership:** Who creates roots, who may retain old roots, and when are they released?
8. **Retention:** Is undo/cache/snapshot bounded by version count or byte budget?
9. **GC:** Do we know which roots hold the retained graph and what allocation/peak heap looks like?
10. **Concurrency:** Are roots safely published, and do readers hold consistent snapshots?
11. **CAS retry:** Are update callbacks pure and safe to re-run?
12. **Domain:** Is structural sharing being confused with transactions, conflict merging, or I/O rollback?
13. **Laziness:** Do streams/closures hold sources or resources too long?
14. **Batching:** Can a builder/transient be used and then frozen with proper ownership?
15. **Diffing:** Can shared branches be leveraged without treating `==` as a value contract across all structures?
16. **Performance:** Have update, read, allocation, retained heap, GC, and locality been measured on a real workload?
17. **Simplicity:** Is a small, infrequent \(O(n)\) copy easier to maintain?
18. **Testing:** Are old versions, new versions, unchanged branches, no-op updates, and edge cases all correct?

**Summary:** **Structural sharing** allows multiple versions of immutable data to share unchanged nodes, avoiding full copies on every update. With immutable linked lists, `prepend` can reuse the entire tail in \(O(1)\); with balanced trees, path copying can create roughly \(O(\log n)\) nodes per point update; persistent vectors/maps leverage wide-branching trees and hash tries for sharing at scale. **However, every live root can retain an entire graph of nodes and large payloads**, meaning retained memory, allocations, cache locality, and GC must be managed. Understanding version lifecycles, bounding history, protecting deep immutability, and measuring the right workload turns persistent structures into an effective choice — rather than merely trading mutation for resource-heavy copies.

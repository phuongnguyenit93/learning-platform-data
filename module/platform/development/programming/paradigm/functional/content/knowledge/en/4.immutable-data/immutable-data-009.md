# Copying Cost, Structural Sharing, and Old Version Lifetime

An immutable object cannot be mutated in place, so when data changes, the program must represent **a new value**. That raises a pragmatic question: if a list has one million elements and only one element changes, must we copy one million elements on every update? And if multiple versions point to shared parts of the data, why does retaining an old version sometimes make heap usage keep growing?

In the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module, we study these exact trade-offs: **copying cost**, **structural sharing**, **versioned persistent data structures**, and **old version lifetime**. The goal is not to claim immutability is always faster, but to know how to **measure the true cost and choose an appropriate data-ownership model**.

An opening diagram:

~~~text
Mutable update:
  version A [a, b, c, d] --set(2,x)--> [a, b, x, d]
            ^ mutated in place; A is no longer the old snapshot.

Full-copy immutable update:
  version A [a, b, c, d]
  version B [a, b, x, d]  (a new collection)

Structural-sharing immutable update:
  version A ---- root A ---+--- old branch 1
                          +--- old branch 2
  version B ---- root B ---+--- shares old branch 1
                          +--- new branch 2
~~~

**After this lesson, you will be able to:**

- Distinguish **mutable object**, **unmodifiable view**, **shallow immutable collection**, **deep immutable value**, **snapshot**, and **persistent data structure**.
- Estimate time complexity, allocated object counts, and retained memory of *full copy*, *path copying*, *copy-on-write*, and *structural sharing*.
- Explain how `cons` lists, persistent trees, vector tries, and HAMTs share **immutable** branches across multiple versions.
- Analyze reference graphs to identify **why an old version remains alive**, when GC can reclaim it, and why a cache or iterator can keep an entire object graph alive.
- Use `AtomicReference` to publish **immutable snapshots** safely and understand the limits of compare-and-set, retries, and version conflicts.
- Build a complete **Java 17** example: a *persistent segment tree* storing inventory quantities where every update copies only the path while old versions stay intact.
- Test values, node sharing, costs, multiple versions, concurrent updates, and general properties of immutable structures.
- Make grounded design decisions: **when to use full copies, when to use persistent collections, when to use bounded mutable state, and when a history cleanup policy is needed**.

In this lesson, *persistent* means **preserving old logical versions after updates**, which is **not synonymous** with data automatically being saved to disk or surviving JVM restarts. This concept is easily confused with *database persistence*.

## 1. The New-Value Problem: Do Not Mutate Old Data

Suppose an order has these lines:

~~~java
record Line(String sku, int quantity) {}

List<Line> before = List.of(
    new Line("JAVA", 2),
    new Line("FP", 1),
    new Line("BOOK", 3)
);
~~~

We want to raise `"FP"`'s quantity to 4 while keeping `before` to produce a reconciliation report. With an **immutable update**, the call produces a separate value:

~~~java
List<Line> updated = new java.util.ArrayList<>(before);
updated.set(1, new Line("FP", 4));
List<Line> after = List.copyOf(updated);

System.out.println(before.get(1).quantity()); // 1
System.out.println(after.get(1).quantity());  // 4
~~~

Here `Line` is a record holding only `String` and `int`, neither containing mutable state modifiable from outside. Creating `after` does not modify `before`, so a request that already captured `before` can keep computing with the old quantity.

### 1.1. Benefits of Multiple Versions

An immutable value can be:

- Passed through `map`/`filter`/`fold` stages without worrying that a downstream function alters already-validated data.
- Shared across multiple reading threads once the snapshot is **safely published**.
- Retained for `undo`/`redo`, optimistic UI updates, or *what-if* simulations.
- Used as deterministic input for pure functions, tests, and memoization when keys/values are sufficiently immutable.
- Held within a task to read consistently at one revision within an appropriate protocol scope.

### 1.2. Costs That Cannot Be Ignored

New values must be constructed or described. That may require:

- Copying `n` references of an array or `ArrayList`.
- Allocating new nodes along an update path in a tree.
- Recomputing hashes, checksums, or node metadata.
- Retaining extra old versions, preventing old nodes from being **reclaimed by GC**.
- Increasing object counts and pointer indirection, adding CPU cache and GC pressure.

No approach is "free". Structural sharing optimizes **different cost dimensions** depending on access patterns and version lifetimes.

## 2. Four Frequently Conflated Meanings of "Immutable"

| Concept | What Is Guaranteed | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| **Mutable object** | State can be mutated via API/alias | Preserving old value after changes |
| **Unmodifiable view** | Holder cannot mutate through the view | Backing collection stays unchanged |
| **Shallow immutable snapshot** | Collection structure cannot be mutated and is detached from source | Mutable elements stay unchanged |
| **Deep immutable value** | Every observable component under the model stays unchanged | Zero allocations or low memory usage |
| **Persistent data structure** | Creating a new version keeps old versions valid | Automatic database saving, built-in retention/eviction |

**Unmodifiable** restricts the **mutating API**; **immutable** means **the value never changes** within the observable boundary; **persistent** means the ability to **keep reusing value versions after updates**. The three are related, not identical.

### 2.1. An Unmodifiable View Can Still See Source Data Change

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]
~~~

The caller cannot call `view.add("C")`, yet the view is not an independent snapshot. Calling it an immutable snapshot and passing it into a computation that expects the same input to yield the same output hides a dependency on `source`.

### 2.2. `List.copyOf` Snapshots Structure, Not Elements Deeply

~~~java
final class MutableItem {
    int quantity;
    MutableItem(int q) { this.quantity = q; }
}

MutableItem item = new MutableItem(2);
List<MutableItem> source = new ArrayList<>(List.of(item));
List<MutableItem> snapshot = List.copyOf(source);

source.clear();
System.out.println(snapshot.size()); // 1

item.quantity = 9;
System.out.println(snapshot.get(0).quantity); // 9
~~~

`List.copyOf` **severs aliasing with the source list structure** when needed, yet still keeps references to the elements. If elements are mutable objects, *a value snapshot of the elements* has not yet been achieved.

### 2.3. `record` Does Not Make an Entire Object Graph Immutable

~~~java
record Cart(List<MutableItem> items) {}

Cart cart = new Cart(source);
~~~

`Cart.items()` returns a reference to the passed `List`. Even though the record component is `final`, callers can mutate referenced objects. For a truly stable model, use **immutable elements** and defensive copying:

~~~java
record ItemValue(String sku, int quantity) {}

record SafeCart(List<ItemValue> items) {
    SafeCart {
        items = List.copyOf(items);
    }
}
~~~

Prerequisite: `ItemValue` holds immutable `String` and primitives; if `byte[]` or nested mutable lists are added later, snapshot depth must be re-evaluated.

## 3. Full Copying Cost

Consider an array of `n` elements and an operation changing **one element**:

~~~java
int[] original = {10, 20, 30, 40};
int[] next = original.clone();
next[2] = 99;
~~~

For a primitive array:

- Creating a new array takes \(O(n)\) copy time.
- Uses an extra \(O(n)\) memory for the new array.
- `original` stays intact; `next` is independent in element values.

For a **reference** array, copying the array only copies references: it does not deep-copy referenced objects.

### 3.1. Immutable Example via Full Copy

~~~java
static <T> List<T> withReplaced(
        List<T> input, int index, T value) {
    List<T> copy = new java.util.ArrayList<>(input);
    copy.set(index, value);
    return List.copyOf(copy);
}
~~~

With `n` elements, replacing at any position takes \(O(n)\) to copy references. This is straightforward to read and verify, suitable for small lists or sparse updates.

**Limits:** `List.copyOf` rejects nulls, and `withReplaced` does not deep-snapshot mutable elements. A `List<T>` does not necessarily represent a value immutable enough to serve as a cache key or be safely shared concurrently.

### 3.2. When Retaining Very Many Full Versions

Suppose we keep `v` versions, each an independent array of `n` elements:

\[
\text{Memory for element storage}=\Theta(vn).
\]

An illustrative estimate counting **only reference slots**, assuming 8-byte references (actual size depends on the JVM and *compressed oops*):

~~~text
n = 1,000,000 entries
v = 100 versions
8 bytes / reference (assumed)

100 × 1,000,000 × 8
  = 800,000,000 bytes
  ≈ 763 MiB
~~~

This excludes array headers, alignment, collection wrappers, metadata, element objects, GC overhead, and other structures. It is an **estimate to show the trend**, not an exact memory figure for a specific JVM.

### 3.3. Yet Full Copying Is Not Always Bad

An `ArrayList` stores references **contiguously**, typically friendly to CPU caches during iteration and indexed access. Individual tree nodes involve many objects and pointer chasing. When `n` is small or updates are infrequent, full copying can be **faster** than a persistent tree despite a worse Big-O bound.

**Performance lesson:** prefer measuring with a realistic workload rather than concluding "\(O(\log n)\) is always faster than \(O(n)\)" when small `n`, allocation overhead, and cache locality dominate.

## 4. Shallow Copy, Deep Copy, and Ownership Protection

When reviewing copying cost, always ask **"what is actually being copied?"**.

~~~text
Original List ----------> Item A (mutable)
                      \-> Item B (mutable)

Shallow copy List ------> Item A (same reference)
                      \-> Item B (same reference)

Deep value snapshot ---> Item A' (immutable value)
                      \-> Item B' (immutable value)
~~~

### 4.1. Shallow Copy Can Be Enough

For `List<String>` or `List<record Line(String,int)>`, elements are already immutable, so copying only the list structure suffices to create a value snapshot under that model.

### 4.2. Deep Copy Is Not Free

If an object graph has millions of mutable nodes, deep-copying the whole graph can consume substantial time and memory, sometimes needing to handle **cycles**, **sharing**, and identity. Naive deep copying can:

- Loop infinitely on cycles.
- Break aliasing where two references intentionally point to the same object.
- Duplicate huge objects unnecessarily.
- Leave a mutable alias in an overlooked field.

A better solution is often to **normalize mutable inputs into value types** at I/O/validation boundaries and work solely with immutable values inside.

### 4.3. `List.copyOf` and `Stream.toList` Have Different Contracts

| Java API | Primary Result | Null Elements | Notes |
| --- | --- | --- | --- |
| `Collections.unmodifiableList(x)` | View blocking mutation via the view | Follows backing list | Backing list changes remain visible |
| `new ArrayList<>(x)` | Mutable shallow copy | Allows null | Callers can still mutate it |
| `List.copyOf(x)` | Structural unmodifiable snapshot | **Disallows null** | May reuse an already-unmodifiable input collection |
| `stream.toList()` | Unmodifiable List from traversal | May contain null | Does not deep-copy elements |
| `Collectors.toList()` | A List with no specific type/mutability guarantee | Depends on collector | Should not assume it is always `ArrayList` |

`List.copyOf` **may** return the same existing immutable collection rather than always allocating a new one; the contract does not require "a physical copy every time". What matters is **value-snapshot semantics**, not object identity or allocation count.

## 5. Structural Sharing: Reusing Unchanged Parts

**Structural sharing** means new and old versions can both reference **immutable nodes** holding unchanged parts of the data. New nodes are created only along the paths/branches that must change:

~~~text
Version 0:               Version 1:
     A                       A'
    / \                     /  \
   B   C                   B    C'
      / \                      /  \
     D   E                    D    E'

Shared: B, D (same immutable objects)
New: A', C', E'
Old version: A, C, E remain untouched.
~~~

This forms a **directed acyclic graph (DAG)**, not two completely disjoint trees: multiple roots can point to the same subtree.

### 5.1. The Most Important Correctness Condition

**Shared nodes must be immutable along every observable path.** If thread A mutates node B while version 0 and version 1 both use B, both versions change value.

~~~text
Unsafe:
  oldRoot ----> shared MutableNode
  newRoot ----> shared MutableNode
                        |
                     node.value = 99

Safe:
  oldRoot ----> immutable Node(value=10)
  newRoot ----> immutable Node(value=10)
  changed part -> new Node'(value=99)
~~~

### 5.2. You Can Share Data Without Retaining Every Version

Keeping `latestRoot` does not automatically mean keeping all old roots. When no references remain to an old version, nodes **belonging exclusively to that version** become eligible for GC. Nodes still referenced by the new root **must stay alive** because they are part of the current data.

## 6. A Simple Example: Persistent Singly Linked List

An immutable singly linked list has the structure:

~~~java
record Cons<T>(T head, Cons<T> tail) {}
~~~

To prepend at the head, allocate only **one node**:

~~~java
Cons<Integer> old = new Cons<>(2, new Cons<>(3, null));
Cons<Integer> next = new Cons<>(1, old);

System.out.println(old.head());  // 2
System.out.println(next.head()); // 1
System.out.println(next.tail() == old); // true
~~~

`next` shares the entire tail `old`. If values of `T` are also immutable, one *prepend*:

- Takes \(O(1)\) time.
- Uses \(O(1)\) additional node memory.
- Leaves both versions usable.

### 6.1. Not Every Update Is O(1)

In a singly linked list, replacing an element at position `k` must **rebuild the prefix from the head up to `k`** to link into the immutable tail:

\[
\text{Time } O(k),\qquad
\text{new nodes }O(k).
\]

If `k` is near the end of the list, the cost is still \(O(n)\). Structural sharing **does not automatically make every update fast**; choose the structure to match the access pattern.

### 6.2. With Java Records, Protect Mutable Elements

`Cons<List<String>>` can still contain a mutable `List`. Having a final component reference on `Cons` does not make the entire `head` value deeply immutable. When building a general persistent collection, **element ownership contracts** must be defined separately.

## 7. Persistent Vectors: Shallow Trees with High Branching

A persistent vector typically uses a **wide-branching tree**, such as branching factor 32, rather than a linked list. The index is split into bit chunks to traverse each level:

~~~text
                Root
       /         |         \
    Node       Node        Node
   / ... \    / ... \     / ... \
  chunks      chunks       chunks

set(index,value):
  allocate new nodes along the path to index's chunk;
  other nodes/chunks are shared.
~~~

If each node has at most \(b\) branches, height is roughly:

\[
h=\lceil\log_b n\rceil.
\]

With `b=32`, height remains tiny even for very many elements. A **random access** or **set** on a properly designed persistent vector typically takes \(O(\log_b n)\) steps, and path copying allocates roughly \(O(\log_b n)\) nodes (each node may contain a fixed-size reference array of length `b`).

### 7.1. Constant-Factor Trade-Offs

Copying a vector node may copy **an entire 32-reference array**, not 1 reference. Practical cost is thus closer to:

~~~text
O(b × log_b n) references copied per update
~~~

with `b` treated as a constant. This lowers height and improves locality compared to a pure binary tree, though no single branching factor is optimal for every JVM and workload.

### 7.2. Append, Pop, and Tail Optimization

Many persistent vectors maintain a **tail chunk** so `append` is usually fast, with special handling when the tail fills up. Complexity may be described as *amortized* or bounded depending on the specific design. Avoid asserting that every vector in every library performs the exact same number of allocations for every operation.

### 7.3. What If the Workload Is Large Sequential Scans?

An `int[]` or primitive array has better locality than a multi-object tree. When scanning dominates and updates are rare, **full-copy snapshots can be more sensible**; benchmark before picking a persistent vector merely because immutability is a goal.

## 8. Persistent Maps and HAMTs

A **Hash Array Mapped Trie (HAMT)** uses chunks of a hash to traverse a multi-way trie. Updating a key usually requires **path copying** only the nodes along the route to that key's entry.

~~~text
hash(key) = 10101...
             | |
      each bit group selects a trie branch
             |
             v
       node -> node -> entry

put(key, value):
  root' -> node' -> node' -> new entry
             \--> unchanged branches are shared.
~~~

Implementations may use **bitmap-indexed nodes**, compact arrays, and specialized node types to save memory. This is a design pattern, not a built-in structure with those exact properties in `java.util.HashMap`.

### 8.1. Cost by Hash Width

With reasonably well-distributed hashes and a fixed branching factor, depth stays small, and operations are often described as near \(O(\log_b n)\) or practically near-constant for fixed-width hashes. However:

- **Hash collisions** can create buckets or collision nodes requiring search across multiple entries.
- Key `hashCode`/`equals` itself can be expensive.
- Mutable keys changing their hash after insertion cannot be fixed even by an immutable map.
- Some operations may rebuild node arrays or manage differing bitmaps.
- Iterators can retain a root and keep many nodes alive.

Therefore, do not claim "HAMT is strictly O(1) in all cases" or ignore key costs.

### 8.2. When Are Persistent Maps Appropriate?

When an application needs:

- Many `key -> value` snapshots at different points in time.
- Frequent updates modifying only a few keys each time.
- Sharing immutable submaps across versions.
- Pure transformations and undo/redo.

For small datasets or simple read-through caches, `Map.copyOf(newHashMap)` can still be plenty good, with fewer abstraction layers and easier debugging.

## 9. Persistent Trees: Path Copying and Balancing

A binary search tree with immutable nodes:

~~~java
record Node(int key, String value, Node left, Node right) {}
~~~

When changing one key's value, we allocate **a new node at that key and every ancestor back to the root**, leaving untouched branches intact:

~~~text
            oldRoot                    newRoot
            /    \                     /     \
           L      R                   L       R'
                 / \                         /  \
                A   B                       A    B'

   L and A are shared; only R', B', and newRoot are newly created.
~~~

If the tree stays balanced over \(n\) elements:

- `get`: \(O(\log n)\).
- `set`: \(O(\log n)\) time and new path nodes.
- Keeping many versions: adds roughly \(O(\log n)\) nodes **per update**, alongside the initial \(O(n)\) backbone.

If the tree is **unbalanced**, height can reach \(O(n)\), making path copying \(O(n)\). Use AVL, Red–Black, treaps, or specialized structures if worst-case guarantees are required.

### 9.1. Rotations Do Not Require Mutating Old Nodes

Persistent AVL/Red–Black trees express rotations by creating **new immutable nodes**, preserving unchanged subtrees. Both balance invariants and old-version guarantees hold.

### 9.2. Why Choose a Persistent Segment Tree for the Practice Case Study?

A segment tree fits well when:

- Slots have **fixed** integer indices (`0..n-1`).
- Each slot holds a non-negative quantity.
- You need `get`, `set`, `sum(range)`, and `total`.
- Every update touches **one path from root to leaf**.

It makes proving \(O(\log n)\) update cost, counting shared nodes, and simulating concurrent inventory snapshot readers straightforward.

A segment tree **is not a drop-in replacement for an arbitrary-keyed map**. If SKUs appear and disappear without stable indices, you may need a persistent map or a versioned `SKU -> index` mapping layer.

## 10. Cost Comparison Table by Workload

Let `n` be the number of elements and `v` be the number of retained versions. These numbers are **typical model complexities**, not guarantees for every library or configuration.

| Structure / Operation | Index / Key Read | One Small Change | Memory for `v` Retained Versions | Notes |
| --- | --- | --- | --- | --- |
| In-place mutable array/list | \(O(1)\) index | \(O(1)\) | \(O(n)\) for latest | Does not preserve old versions |
| Full-copy array/list | \(O(1)\) index | \(O(n)\) | \(O(vn)\) | Simple, good locality |
| Persistent linked list, prepend | \(O(1)\) head | \(O(1)\) | \(O(n+v)\) for `v` prepends | Random access \(O(n)\) |
| Persistent linked list, set at `k` | \(O(k)\) | \(O(k)\) | Depends on retained prefixes | Suffix after `k` is shared |
| Balanced persistent tree | \(O(\log n)\) | \(O(\log n)\) | \(O(n+v\log n)\) | Height must stay bounded |
| Persistent vector trie | \(O(\log_b n)\) | \(O(\log_b n)\) nodes | Approx. \(O(n+v\,b\log_b n)\) refs | `b` is fixed branching factor |
| HAMT map | Per hash/trie | Per hash/trie | Depends on hash spread & versions | Account for keys/hashes/collisions |
| `CopyOnWriteArrayList` | \(O(1)\) index | \(O(n)\) array copy | Depends on old iterators/snapshots | Fits very read-heavy, write-rare use |

In the table, \(O(n+v\log n)\) means **one initial structure** plus up to \(v\) path-copied updates on a balanced structure, when all versions are kept. If only the latest is kept, replaced old nodes can be reclaimed, so steady-state memory and allocation rate differ.

### 10.1. Comparing Node Counts on an Example with `n = 8`

A complete binary segment tree over `8` leaves has:

\[
2n-1=15\text{ nodes}.
\]

When replacing 1 leaf, there are 3 ancestor levels plus the leaf itself, creating **4 new nodes**:

~~~text
Original version:
  15 nodes

New version (set 1 slot):
  4 new nodes
  11 existing nodes shared

If both roots retained:
  15 + 4 = 19 distinct nodes

If only latest root retained:
  15 nodes reachable from latest;
  replaced old-only nodes become GC-eligible.
~~~

These exact numbers apply to a full balanced tree with `n=8`; when `n` is not a power of 2, path length can vary by 1 level.

### 10.2. Time Cost and Retention Are Distinct Measurements

Two commands can each allocate 4 nodes:

~~~text
Version 0 -> Version 1
Version 1 -> Version 2
~~~

Yet if only `Version 2` is retained, nodes belonging exclusively to versions 0 and 1 need not stay alive. If all three roots are kept in `history`, they remain reachable. **Allocation rate is not retained heap.**

### 10.3. Reading All Data Still Has a Cost

A persistent tree takes \(O(\log n)\) per indexed lookup with pointer indirections. Materializing millions of elements into a `List` still requires at least \(O(n)\) time and usually \(O(n)\) output space. Structural sharing speeds up **updates and version retention**, not full-dataset scans or serialization, which stay \(O(n)\).

## 11. Structural Sharing and Deep Immutability Form a Paired Requirement

A multi-node shared graph is safe only when **shared reference paths expose no mutable state that could be altered unexpectedly**.

Buggy example:

~~~java
record Leaf(List<Integer> values) {}

List<Integer> source = new java.util.ArrayList<>(List.of(1, 2));
Leaf shared = new Leaf(source);
// Multiple versions point to shared.
source.set(0, 99); // Every version observes the new value.
~~~

`Leaf` is a record yet still holds a mutable `List`. Fix:

~~~java
record Leaf(List<Integer> values) {
    Leaf {
        values = List.copyOf(values);
    }
}
~~~

With immutable `Integer` and a **consistently captured source**, the shared node is safe under that model.

### 11.1. Do Not Leave Cache Correctness to Chance

If a `CacheKey` contains `List<MutableOrderLine>`, hash/equality can change when a caller mutates a line. `ConcurrentHashMap` only protects **the map's structural operations**, not key immutability. In persistent structures, every key/value needs a stable equality/hash contract or a clear value snapshot.

### 11.2. External References Must Be Treated as Roots

Even if nodes are declared private, an API returning a mutable `List` extracted from a tree leaf leaks an alias. Auditing a persistent structure requires inspecting the entire **public API**, serialization, `iterator`, `subList`, `view`, lazy computations, and callbacks receiving internal references.

### 11.3. Reference Identity Differs from Value Identity

~~~java
record Point(int x, int y) {}

Point a = new Point(1, 2);
Point b = new Point(1, 2);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
~~~

A persistent implementation may **reuse an equal-content node** or **allocate a new value-equivalent node**. Users of the value API should not rely on `==` for domain equality. However, internal tests may use `==` to **verify reference sharing as a specific optimization**, not as a business result.

## 12. Logical Versions and Update Timing

A persistent collection can form:

~~~text
root_v0
   |
   +--- set(index=3,value=7) ---> root_v1
                                 |
                                 +--- set(index=5,value=4) ---> root_v2
~~~

Each root represents a **complete dataset value at a logical point**, not just a small diff.

### 12.1. Version Numbers and Root References

~~~java
record Snapshot(long revision, Object immutableRoot) {}
~~~

This is conceptual. A snapshot can carry `revision` so external protocols know which version the data belongs to. However, **a revision never replaces the node value**; reusing the same revision for two different contents can break caches, optimistic concurrency, or audits.

### 12.2. Snapshots Do Not Update Themselves

If a caller holds `Snapshot v0`, it continues seeing v0 even after the system publishes v1. That is **immutability's advantage** for request stability. If "always latest" is required, callers must **fetch the new snapshot** or use an explicit update protocol.

### 12.3. Read Consistency and Freshness Are Two Separate Goals

- **Consistent snapshot:** one computation uses fields belonging to the same snapshot.
- **Freshness:** is the snapshot recent enough under business rules?

An immutable snapshot can be **consistent yet stale**. Systems still need policies for when requests must fetch a newer revision and when expired revisions are rejected.

## 13. Old Version Lifetime: How GC Views Reachability Graphs

The garbage collector does not care whether a variable is named `oldVersion` or `currentVersion`. It tracks which objects are **reachable from GC roots** (thread stacks, static fields, and runtime-tracked references).

~~~text
GC roots
  |
  +--> AtomicReference.current --> root_v2 --> new nodes + shared nodes
  |
  +--> history[0] -----------> root_v0 --> old nodes + shared nodes
  |
  +--> history[1] -----------> root_v1 --> old nodes + shared nodes

  shared subtrees are pointed to by multiple roots.
  old-only subtrees stay alive while old roots remain reachable.
~~~

### 13.1. Retaining One Root Can Retain an Entire Large Graph

A `List<Version>` history holds only **a few root references**, yet each root can point to thousands or millions of nodes. **You cannot deduce retained memory from the length of the history list.**

### 13.2. Dropping an Old Root May Not Reclaim Shared Nodes

If only `root_v0` is dropped while `root_v1` still uses some older nodes, those shared nodes are not reclaimed—and **must not be**: they are live data of `v1`.

If all old roots are dropped, only nodes **unreachable from the current root or any other root** become GC-eligible. Exact collection timing depends on the collector, heap pressure, and collection cycles; `history.clear()` offers no guarantee of immediate deletion.

### 13.3. Reclaiming Old Versions Never Corrupts the Current Structure

Every version is immutable; the current root does not depend on old roots staying alive. Once external references disappear, the JVM can free nodes belonging solely to old versions without "undoing" or modifying current nodes.

### 13.4. Two Formulas for Estimation

Starting from a tree with `n` elements where each path-copy update takes \(O(\log n)\):

~~~text
Only current root retained:
  live nodes ≈ O(n)
  allocation ≈ O(log n) per update
  replaced old-only nodes become GC-eligible

All v historical roots retained:
  live distinct nodes can grow up to
  O(n + v log n)
  (under a model where each update touches one balanced path)
~~~

If each version alters **thousands of keys** instead of one key, newly allocated nodes per version scale with the number of affected paths and their overlap; do not apply `v log n` blindly to bulk updates.

## 14. Why Do Old Versions Outlive Expectations?

Common "retention anchors":

1. **Undo stacks / timelines / event histories** holding old roots without bounds.
2. **Caches** keyed by version or storing snapshots as values without eviction.
3. **Listener / callback closures** capturing a `snapshot` variable and never deregistering.
4. **Iterators or lazy Streams** holding references to collections/roots until disposed or exhausted.
5. **Long-running requests, async tasks, or futures** holding input snapshots while awaiting I/O.
6. **Test fixtures and debug tooling** keeping a large version collection in a static field.
7. **Metrics/tag labels** accidentally holding high-cardinality objects or version strings.
8. **`ThreadLocal`** retaining snapshots across requests if not cleared along the lifecycle.

### 14.1. Example of a Closure Retaining an Entire Root

~~~java
import java.util.function.Supplier;

static Supplier<Long> reader(Snapshot snapshot) {
    return () -> snapshot.revision();
}
~~~

Even though the lambda reads only `revision`, **capturing the entire `snapshot` object** can keep the root and its whole graph alive depending on object structure and JVM optimizations. To shrink the retained graph, capture the needed **primitive value**:

~~~java
static Supplier<Long> leanReader(Snapshot snapshot) {
    long revision = snapshot.revision();
    return () -> revision;
}
~~~

This illustrates reference retention risk; do not assume every JIT/runtime produces identical lambda allocation behavior. What matters is the **reference graph the API permits retaining**.

### 14.2. An Iterator Over an Immutable Snapshot Can Prolong Version Lifetime

An iterator needs access to the chosen root's data. While the iterator stays reachable, the root or subnodes it references can stay reachable too. Lazy APIs are valuable in FP, yet lifecycle management still matters when iterators attach to large datasets or I/O.

### 14.3. `WeakReference` Does Not Replace a Retention Policy

A cache using weak references lets GC reclaim objects once only weak references remain, but:

- Collection timing is non-deterministic.
- Values can vanish between two accesses.
- It cannot satisfy correctness for a transaction that must **pin a consistent snapshot** until work completes.

When you need to keep the latest `N` versions, an **explicit retention policy by version count, count limit, or age** is far more predictable than relying purely on weak/soft references.

## 15. Publishing Immutable Snapshots Across Threads

Creating immutable `record` nodes is not enough if **the reference is published unsafely**. Readers must observe a fully initialized snapshot under the Java Memory Model.

A practical approach:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Version> current =
    new AtomicReference<>(initialVersion);

Version snapshot = current.get();
// snapshot is treated as a stable immutable root.
~~~

If `Version` and its structural nodes are fully constructed before publication and never mutated afterward, `AtomicReference` lets readers observe a **consistent reference** to the published root.

### 15.1. Multiple Mutable Fields Do Not Form an Atomic Snapshot

~~~java
final class MutableState {
    volatile long revision;
    volatile long total;
}
~~~

Two separate `volatile` fields do not form **an atomic pair** `(revision, total)`. A reader can observe one field from one update and the other from another. Publishing **one immutable record** holding both under a single root via **one reference** prevents torn states:

~~~java
record StateSnapshot(long revision, long total) {}

AtomicReference<StateSnapshot> state =
    new AtomicReference<>(new StateSnapshot(0, 0));
~~~

### 15.2. Compare-and-Set (CAS) Prevents Lost Updates on the Root Reference

Two writers both read version 1:

~~~text
Thread A: base=v1 -> computes v2A
Thread B: base=v1 -> computes v2B
Thread A: CAS(v1,v2A) succeeds
Thread B: CAS(v1,v2B) fails
Thread B: re-reads v2A -> computes v3B -> CAS succeeds
~~~

When each update is a **pure function of the read version**, retries can recompute on the latest snapshot without rolling back old nodes.

### 15.3. CAS Does Not Automatically Resolve Business Conflicts

A retried **`set(index, quantity)`** operation can overwrite another writer's change. The data structure remains **thread-safe**, yet if the rule requires "update only if the version has not changed", you need an **expected revision** API or an explicit conflict protocol.

`CAS` only guarantees atomic root-reference swapping; it **does not guarantee** that a client's business decision made on earlier data is still valid at commit time.

### 15.4. CAS Retries Have Allocation Cost

Every attempt builds a new \(O(\log n)\) node path. If CAS fails, that path is never published and becomes garbage; the thread rebuilds on the new root. Under heavy contention, allocation and GC pressure can surge even though only one new version commits per step.

Hence claiming "lock-free CAS is always faster than locking" is false. Measure **throughput, retry counts, p99 latency, and allocation rate** under realistic workloads.

## 16. Case Study: Multi-Version Snapshot Inventory System

### 16.1. Problem Statement and Boundaries

A store manages `n` inventory slots, indexed `0` through `n-1`, each holding a **non-negative quantity**. This model omits SKUs; the `SKU -> slot` mapping is assumed **stable across versions**.

Required API:

- `empty(n)`: creates version 0 with all slots at quantity 0.
- `at(version,index)`: reads a slot at a **specific version**.
- `set(version,index,quantity)`: returns a new version **without mutating the old version**.
- `rangeSum(version,from,to)`: sum over half-open interval `[from,to)`.
- `total(version)`: sum across all slots.
- `sharedNodes(old,new)`: **diagnostic** count of shared nodes by reference identity, not a domain API.
- `InventoryStore.snapshot()`: safely reads the current version across threads.
- `InventoryStore.update(...)`: updates the root via CAS, retrying if another thread commits first.
- `InventoryStore.updateIfRevision(...)`: commits only if the current revision matches expectation.

Design goals:

1. **Immutability:** root and nodes are records with `final` fields; no setter APIs.
2. **Pure updates:** `set(version,index,quantity)` returns a new `Version`, leaving the input `Version` unchanged.
3. **Structural sharing:** only nodes along the path to the modified slot are newly allocated.
4. **Exact totals:** `BigInteger` totals prevent `long` overflow.
5. **Balanced shape:** splits intervals into left/right halves so height is \(O(\log n)\).
6. **Snapshot-safe:** readers holding a published `Version` are insulated from subsequent writers.
7. **Explicit version lifetime:** `InventoryStore` retains only current; callers decide whether to retain history.

**Intentional limits:** the example implements only `set` over a fixed set of slots, not a production inventory engine. There are no reservations, SKU mappings, database transactions, authorization, auditing, idempotency, or cross-transaction negative-stock locks.

### 16.2. Tree Diagram for `n = 8`

~~~text
Range [0,8)                  total store inventory
             root
          /        \
      [0,4)        [4,8)
      /   \        /   \
   [0,2) [2,4)  [4,6) [6,8)
    / \    / \    / \    / \
    0  1   2  3   4  5   6  7

set slot 3:
  copy leaf 3
  copy [2,4)
  copy [0,4)
  copy root [0,8)
  remaining branches are shared.
~~~

Because each node stores the **sum of its subrange**, `total` simply reads `root.sum`: \(O(1)\). `rangeSum` descends only into overlapping branches and can reuse `sum` directly for subtrees fully contained in the interval.

## 17. Complete Java 17 Code: `PersistentInventoryDemo`

Below is **one standalone Java file**. It uses only JDK 17; no external persistent collection library is required.

~~~java
import java.math.BigInteger;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

public final class PersistentInventoryDemo {

    // Internal structure created only via class factories/updates.
    // Node is an immutable value object; null children mark a leaf.
    private record Node(BigInteger sum, Node left, Node right) {
        Node {
            Objects.requireNonNull(sum, "sum");
            if (sum.signum() < 0) {
                throw new IllegalArgumentException("Negative node sum");
            }
            if ((left == null) != (right == null)) {
                throw new IllegalArgumentException("Incomplete node");
            }
            if (left != null
                    && !sum.equals(left.sum().add(right.sum()))) {
                throw new IllegalArgumentException(
                    "Node does not reconcile"
                );
            }
        }
    }

    // One single root reference for the entire snapshot.
    record Version(long revision, int size, Node root) {
        Version {
            if (revision < 0 || size <= 0 || root == null) {
                throw new IllegalArgumentException("Invalid Version");
            }
        }
    }

    // Build a balanced n-leaf tree with all initial quantities = 0.
    private static Node build(int lo, int hi) {
        if (hi - lo == 1) {
            return new Node(BigInteger.ZERO, null, null);
        }
        int mid = lo + (hi - lo) / 2;
        Node left = build(lo, mid);
        Node right = build(mid, hi);
        return new Node(left.sum().add(right.sum()), left, right);
    }

    static Version empty(int size) {
        if (size <= 0 || size > 1_000_000) {
            throw new IllegalArgumentException(
                "Size outside demo limit"
            );
        }
        return new Version(0L, size, build(0, size));
    }

    private static void requireIndex(Version version, int index) {
        Objects.requireNonNull(version, "version");
        if (index < 0 || index >= version.size()) {
            throw new IndexOutOfBoundsException(index);
        }
    }

    // Read a leaf along the path from root.
    private static BigInteger at(
            Node node, int lo, int hi, int index) {
        if (hi - lo == 1) {
            return node.sum();
        }
        int mid = lo + (hi - lo) / 2;
        return index < mid
            ? at(node.left(), lo, mid, index)
            : at(node.right(), mid, hi, index);
    }

    static BigInteger at(Version version, int index) {
        requireIndex(version, index);
        return at(version.root(), 0, version.size(), index);
    }

    // Path copying: replace only one path from root to leaf.
    private static Node setNode(
            Node node, int lo, int hi,
            int index, BigInteger newQuantity) {
        if (hi - lo == 1) {
            return node.sum().equals(newQuantity)
                ? node
                : new Node(newQuantity, null, null);
        }

        int mid = lo + (hi - lo) / 2;
        Node left = node.left();
        Node right = node.right();

        if (index < mid) {
            left = setNode(
                left, lo, mid, index, newQuantity
            );
        } else {
            right = setNode(
                right, mid, hi, index, newQuantity
            );
        }

        // Unchanged data -> keep the whole subtree/root as-is.
        if (left == node.left() && right == node.right()) {
            return node;
        }
        return new Node(left.sum().add(right.sum()), left, right);
    }

    // Pure update: no global state, never mutates old version.
    static Version set(
            Version version, int index, BigInteger newQuantity) {
        requireIndex(version, index);
        Objects.requireNonNull(newQuantity, "newQuantity");
        if (newQuantity.signum() < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }

        Node next = setNode(
            version.root(), 0, version.size(),
            index, newQuantity
        );

        // No-op: version identity and revision stay unchanged.
        if (next == version.root()) {
            return version;
        }

        return new Version(
            Math.addExact(version.revision(), 1L),
            version.size(),
            next
        );
    }

    static BigInteger total(Version version) {
        Objects.requireNonNull(version, "version");
        return version.root().sum();
    }

    private static BigInteger rangeSum(
            Node node,
            int lo, int hi,
            int from, int to) {
        if (to <= lo || hi <= from) {
            return BigInteger.ZERO;
        }
        if (from <= lo && hi <= to) {
            return node.sum();
        }
        int mid = lo + (hi - lo) / 2;
        return rangeSum(node.left(), lo, mid, from, to)
            .add(rangeSum(node.right(), mid, hi, from, to));
    }

    static BigInteger rangeSum(
            Version version, int from, int to) {
        Objects.requireNonNull(version, "version");
        if (from < 0 || from > to || to > version.size()) {
            throw new IndexOutOfBoundsException(
                "Invalid half-open range"
            );
        }
        return rangeSum(version.root(), 0, version.size(), from, to);
    }

    private static int countNodes(Node node) {
        if (node.left() == null) {
            return 1;
        }
        return 1 + countNodes(node.left())
            + countNodes(node.right());
    }

    static int countNodes(Version version) {
        Objects.requireNonNull(version, "version");
        return countNodes(version.root());
    }

    // Uses identity strictly to measure structural sharing,
    // never to drive business values.
    private static int sharedNodes(Node a, Node b) {
        if (a == b) {
            return countNodes(a);
        }
        if (a.left() == null) {
            return 0;
        }
        return sharedNodes(a.left(), b.left())
            + sharedNodes(a.right(), b.right());
    }

    static int sharedNodes(Version a, Version b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (a.size() != b.size()) {
            throw new IllegalArgumentException(
                "Cannot compare different sizes"
            );
        }
        return sharedNodes(a.root(), b.root());
    }

    // Imperative shell: holds reference to the current root.
    static final class InventoryStore {
        private final AtomicReference<Version> current;

        InventoryStore(int size) {
            current = new AtomicReference<>(empty(size));
        }

        Version snapshot() {
            return current.get();
        }

        // Retry on CURRENT snapshot, avoiding lost updates.
        Version update(int index, BigInteger newQuantity) {
            for (;;) {
                Version observed = current.get();
                Version proposed = set(
                    observed, index, newQuantity
                );
                if (proposed == observed) {
                    return observed;
                }
                if (current.compareAndSet(observed, proposed)) {
                    return proposed;
                }
                // Another writer committed -> re-read and recompute.
            }
        }

        // Optimistic protocol: caller must supply expected revision.
        // On conflict, never blindly overwrite decisions from an old snapshot.
        Optional<Version> updateIfRevision(
                long expectedRevision,
                int index,
                BigInteger newQuantity) {
            Version observed = current.get();
            if (observed.revision() != expectedRevision) {
                return Optional.empty();
            }
            Version proposed = set(
                observed, index, newQuantity
            );
            return current.compareAndSet(observed, proposed)
                ? Optional.of(proposed)
                : Optional.empty();
        }
    }

    public static void main(String[] args) {
        Version v0 = empty(8);
        Version v1 = set(v0, 3, BigInteger.valueOf(7));
        Version v2 = set(v1, 5, BigInteger.valueOf(4));

        System.out.println(total(v0)); // 0
        System.out.println(total(v1)); // 7
        System.out.println(total(v2)); // 11

        System.out.println(at(v0, 3)); // 0
        System.out.println(at(v1, 3)); // 7
        System.out.println(at(v2, 5)); // 4
        System.out.println(rangeSum(v2, 3, 6)); // 11

        System.out.println(countNodes(v0)); // 15
        System.out.println(countNodes(v1)); // 15
        System.out.println(sharedNodes(v0, v1)); // 11
        System.out.println(sharedNodes(v1, v2)); // 11

        // Reader holds an immutable snapshot while writer updates.
        InventoryStore store = new InventoryStore(8);
        Version oldSnapshot = store.snapshot();
        Version committed = store.update(
            2, BigInteger.valueOf(9)
        );
        System.out.println(at(oldSnapshot, 2)); // 0
        System.out.println(at(committed, 2));   // 9

        System.out.println(
            store.updateIfRevision(
                oldSnapshot.revision(),
                4, BigInteger.ONE
            ).isPresent()
        ); // false: revision 0 is stale.
    }
}
~~~

### 17.1. Assumptions Making the Code Above Correct

- `BigInteger` is immutable; `Node` and `Version` expose no setters.
- `Node` is `private`; external code cannot swap child roots or construct invalid nodes through the business API.
- Every internal node maintains `left.sum + right.sum`, and leaves have no children.
- `size` is fixed per version, and `build` partitions `[0, size)`.
- `setNode` **never mutates input nodes**; it creates new nodes only along the modified path.
- `set` with an unchanged quantity returns the old version, neither incrementing revision nor allocating path nodes after the value check.
- When data changes, revision increments via `Math.addExact`: **no silent `long` wraparound**. Upon reaching `Long.MAX_VALUE`, the API would need another lifecycle/version strategy such as a new epoch; this example does not address that bound itself.
- `rangeSum` uses no global mutable accumulator; results are computed strictly from nodes inside the supplied `Version`.

### 17.2. Why Are `countNodes` and `sharedNodes` Excluded from the Hot Path?

Both functions traverse many nodes to **observe structure**, taking up to \(O(n)\) when counting an entire tree. They are intended for demos and tests, never to be invoked after every order or update in production.

**The core cost of `set` remains \(O(\log n)\)** because it descends and recreates only the path to the updated leaf. Calling `countNodes` inside `set` would destroy the very performance property being demonstrated.

### 17.3. A Secondary Invariant: Repeated Assignment of the Same Value

~~~java
Version v1 = set(v0, 3, BigInteger.valueOf(7));
Version same = set(v1, 3, BigInteger.valueOf(7));

System.out.println(same == v1); // true in this implementation
~~~

This is an **implementation optimization** verified by identity, not a universal guarantee across all persistent collections. The more important domain contract is: `same` and `v1` hold **the same inventory values**, and a no-op leaves revision unchanged in this example.

## 18. Tracing Each Version and Node Count

With `n=8`, the tree has **15 nodes**:

~~~text
                         [0..8) sum=0
                       /             \
                 [0..4)=0          [4..8)=0
                 /     \          /       \
              [0..2) [2..4)     [4..6)   [6..8)
              /   \   /   \     /   \    /    \
             0    1  2    3   4     5   6     7
~~~

### 18.1. `v0 -> v1`: Updating Slot 3

~~~text
set(v0, 3, 7)

Newly created:
  leaf [3,4) with sum=7
  parent [2,4) with sum=7
  parent [0,4) with sum=7
  root [0,8) with sum=7

Shared:
  11 nodes not on the changed path.

v0 still sees sum=0 for every slot.
v1 reads slot 3 = 7.
~~~

Distinct nodes reachable from both roots:

\[
15 + 4 = 19.
\]

If keeping **only root v1**, the tree reachable from root v1 still has 15 nodes. The four replaced nodes from v0's path **are no longer reachable via v1**; without other roots/references, they become GC-eligible.

### 18.2. `v1 -> v2`: Updating Slot 5

~~~text
set(v1, 5, 4)

Newly created:
  leaf [5,6) with sum=4
  parent [4,6) with sum=4
  parent [4,8) with sum=4
  root [0,8) with sum=11

Shared with v1:
  11 nodes.

v1 reads slot 5 = 0.
v2 reads slot 3 = 7, slot 5 = 4.
~~~

`v0`, `v1`, and `v2` coexist and remain valid. No "restore pre-update state" step is required; you simply **hold a reference to the desired root**.

### 18.3. Multi-Version Node Sets and Deduplicated Counting

Counting each tree independently:

~~~text
v0: 15 nodes reachable
v1: 15 nodes reachable
v2: 15 nodes reachable
~~~

**Do not sum 15 + 15 + 15 as actual node memory** when many nodes are shared. In this demo, each update creates 4 new nodes and keeps old ones, so retaining v0, v1, and v2 gives:

~~~text
Distinct nodes = 15 + 4 + 4 = 23.
~~~

That figure excludes the three `Version` objects, the `BigInteger` instances for sums, `AtomicReference`, object headers/alignment, and other structures.

## 19. Complexity and Limits of the Example

| Operation | Time | Allocation / Storage Growth |
| --- | --- | --- |
| `empty(n)` | \(O(n)\) | \(O(n)\) initial nodes |
| `at(version,index)` | \(O(\log n)\) | Allocates no nodes |
| `set(version,index,value)` | \(O(\log n)\) | \(O(\log n)\) nodes if value changes |
| `total(version)` | \(O(1)\) | Allocates no nodes |
| `rangeSum(version,a,b)` | \(O(\log n)\) for contiguous range | Allocates no nodes; `BigInteger` on addition |
| `countNodes(version)` | \(O(n)\) | \(O(\log n)\) recursion stack |
| `sharedNodes(a,b)` | Up to \(O(n)\) | \(O(\log n)\) stack |
| `InventoryStore.update` | \(O(\log n)\) **per attempt** | Multiple attempts possible under contention |

These bounds treat fixed-width integer addition/hashing as constant time. With huge `BigInteger` values, **arithmetic cost depends on digit/bit count**, so Big-O covering arbitrary-precision arithmetic must factor in operand size.

### 19.1. Why Not Use a Fixed Array Directly?

An array gives \(O(1)\) `get` instead of \(O(\log n)\); in-place `set` is \(O(1)\) yet loses old versions. Cloning the array per version takes \(O(n)\). A persistent segment tree trades **indexed lookup speed** for **fewer copied nodes on updates**, while supporting range sums via precomputed metadata.

### 19.2. Structural Sharing Does Not Mean Writes Never Contend

`set(v1,...)` on an immutable root can run concurrently across threads **without mutating shared nodes**. Yet **committing a current root** inside `InventoryStore` still needs CAS to avoid uncoordinated root swaps. We can separate:

~~~text
Pure calculation:
    set(baseVersion, index, value) -> nextVersion

Stateful publication:
    CAS(currentReference, baseVersion, nextVersion)
~~~

This is a natural **functional core / imperative shell** boundary: computing the new value is pure, while deciding which version becomes current is an effect.

### 19.3. No On-Disk Storage

Once the Java process terminates, all in-memory nodes vanish. Persisting versions across restarts requires serializing snapshots or changes to storage with dedicated recovery, transaction, and version protocols. *Persistent data structures* do not replace a persistence layer.

### 19.4. `set` Differs Semantically from `addDelta` Under CAS Retries

`set(index,7)` assigns **an absolute value**; when CAS fails and retries, the final outcome can overwrite another assignment to the same slot in commit order.

`addDelta(index,+2)` is a **current-value-dependent transformation**; on retry, it must read the latest quantity and add, never reusing a sum computed from a stale version. It must also check non-negativity when subtracting.

If a client specifies "set 7 only if the version is still v3", use `updateIfRevision(3,...)`, not auto-retrying `update(...)`. **Immutable structures protect snapshots; update protocols protect business intent.**

## 20. JUnit Jupiter: Testing Invariants, Sharing, and Concurrent Updates

This test class uses **JUnit Jupiter 5**, placed in the same package as `PersistentInventoryDemo`. It is **illustrative test code** for subsequent QA verification; per the scope of STEP 4, this lesson only writes Markdown and checks readback, and compilation/JUnit has **not yet been run**.

### 20.1. Properties to Prove

- Old versions remain unchanged after any `set` on another version.
- Updating one leaf in an 8-slot tree allocates 4 new nodes and keeps 11 shared nodes.
- Setting the exact existing value **changes neither root nor revision** in this implementation.
- `total(v)` equals the independent sum of `at(v,i)` across all slots.
- `rangeSum(v,a,b)` equals the sum over `[a,b)`.
- `set` from one base produces **two independent version branches**.
- Negative inputs, invalid indices, and invalid sizes are rejected.
- Multiple writers updating distinct slots lose no updates under CAS retries.
- `updateIfRevision` rejects stale writes.
- An old snapshot can be retained and read accurately after current advances.

### 20.2. JUnit Test Suite

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class PersistentInventoryDemoTest {

    private static BigInteger n(long value) {
        return BigInteger.valueOf(value);
    }

    @Test
    void oldVersionsStayUnchanged() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));
        var v2 = PersistentInventoryDemo.set(v1, 5, n(4));

        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.total(v0));
        assertEquals(n(7),
            PersistentInventoryDemo.total(v1));
        assertEquals(n(11),
            PersistentInventoryDemo.total(v2));

        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(v0, 3));
        assertEquals(n(7),
            PersistentInventoryDemo.at(v1, 3));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(v1, 5));
        assertEquals(n(4),
            PersistentInventoryDemo.at(v2, 5));
    }

    @Test
    void oneUpdateCopiesFourNodesInEightSlotTree() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));

        assertEquals(15, PersistentInventoryDemo.countNodes(v0));
        assertEquals(15, PersistentInventoryDemo.countNodes(v1));
        assertEquals(11,
            PersistentInventoryDemo.sharedNodes(v0, v1));
    }

    @Test
    void twoUpdatesShareUnchangedSubtrees() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));
        var v2 = PersistentInventoryDemo.set(v1, 5, n(4));

        assertEquals(11,
            PersistentInventoryDemo.sharedNodes(v1, v2));
        assertEquals(n(11),
            PersistentInventoryDemo.rangeSum(v2, 3, 6));
    }

    @Test
    void identicalUpdateIsNoOp() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));
        var same = PersistentInventoryDemo.set(v1, 3, n(7));

        assertSame(v1, same);
        assertEquals(1, same.revision());
        assertEquals(15,
            PersistentInventoryDemo.sharedNodes(v1, same));
    }

    @Test
    void branchingFromOneBaseKeepsBothOutcomes() {
        var base = PersistentInventoryDemo.empty(8);
        var a = PersistentInventoryDemo.set(base, 0, n(10));
        var b = PersistentInventoryDemo.set(base, 7, n(20));

        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.total(base));
        assertEquals(n(10),
            PersistentInventoryDemo.total(a));
        assertEquals(n(20),
            PersistentInventoryDemo.total(b));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(a, 7));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(b, 0));
    }

    @Test
    void queryOverHalfOpenRangeIsExact() {
        var v = PersistentInventoryDemo.empty(5);
        v = PersistentInventoryDemo.set(v, 0, n(2));
        v = PersistentInventoryDemo.set(v, 2, n(7));
        v = PersistentInventoryDemo.set(v, 4, n(11));

        assertEquals(n(20),
            PersistentInventoryDemo.rangeSum(v, 0, 5));
        assertEquals(n(7),
            PersistentInventoryDemo.rangeSum(v, 1, 3));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.rangeSum(v, 3, 4));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.rangeSum(v, 2, 2));
    }

    @Test
    void singleSlotTreeWorks() {
        var v0 = PersistentInventoryDemo.empty(1);
        var v1 = PersistentInventoryDemo.set(v0, 0, n(42));

        assertEquals(1,
            PersistentInventoryDemo.countNodes(v0));
        assertEquals(0,
            PersistentInventoryDemo.sharedNodes(v0, v1));
        assertEquals(n(42),
            PersistentInventoryDemo.total(v1));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.total(v0));
    }

    @Test
    void invalidSizeIndexAndQuantityAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> PersistentInventoryDemo.empty(0));
        assertThrows(IllegalArgumentException.class,
            () -> PersistentInventoryDemo.empty(1_000_001));

        var v = PersistentInventoryDemo.empty(8);
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.at(v, -1));
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.at(v, 8));
        assertThrows(IllegalArgumentException.class,
            () -> PersistentInventoryDemo.set(v, 0, n(-1)));
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.rangeSum(v, 5, 4));
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.rangeSum(v, 0, 9));
    }

    @Test
    void quantityLargerThanLongIsExact() {
        var v0 = PersistentInventoryDemo.empty(3);
        BigInteger huge = BigInteger.TEN.pow(50);
        var v1 = PersistentInventoryDemo.set(v0, 1, huge);
        var v2 = PersistentInventoryDemo.set(v1, 2, huge);

        assertEquals(huge.multiply(n(2)),
            PersistentInventoryDemo.total(v2));
        assertEquals(huge,
            PersistentInventoryDemo.at(v1, 1));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(v1, 2));
    }

    @Test
    void totalEqualsSumOfAllSlots() {
        var v = PersistentInventoryDemo.empty(16);
        for (int i = 0; i < 16; i++) {
            v = PersistentInventoryDemo.set(v, i, n(i * 3L));
        }

        BigInteger independent = BigInteger.ZERO;
        for (int i = 0; i < 16; i++) {
            independent = independent.add(
                PersistentInventoryDemo.at(v, i)
            );
        }

        assertEquals(independent,
            PersistentInventoryDemo.total(v));
        assertEquals(independent,
            PersistentInventoryDemo.rangeSum(v, 0, 16));
    }

    @Test
    void storePublishesNewVersionWithoutChangingSnapshot() {
        var store =
            new PersistentInventoryDemo.InventoryStore(8);
        var old = store.snapshot();
        var committed = store.update(2, n(9));

        assertEquals(0, old.revision());
        assertEquals(1, committed.revision());
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(old, 2));
        assertEquals(n(9),
            PersistentInventoryDemo.at(committed, 2));
        assertEquals(n(9),
            PersistentInventoryDemo.at(store.snapshot(), 2));
    }

    @Test
    void staleExpectedRevisionIsRejected() {
        var store =
            new PersistentInventoryDemo.InventoryStore(8);
        var old = store.snapshot();
        store.update(2, n(9));

        Optional<PersistentInventoryDemo.Version> rejected =
            store.updateIfRevision(
                old.revision(), 3, n(5)
            );

        assertTrue(rejected.isEmpty());
        assertEquals(1, store.snapshot().revision());
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(store.snapshot(), 3));
    }

    @Test
    void correctExpectedRevisionCanCommit() {
        var store =
            new PersistentInventoryDemo.InventoryStore(8);
        var expected = store.snapshot();
        var committed = store.updateIfRevision(
            expected.revision(), 6, n(12)
        );

        assertTrue(committed.isPresent());
        assertEquals(1, committed.orElseThrow().revision());
        assertEquals(n(12),
            PersistentInventoryDemo.at(store.snapshot(), 6));
    }

    @Test
    void concurrentDistinctSlotUpdatesDoNotGetLost()
            throws Exception {
        final int workers = 8;
        var store =
            new PersistentInventoryDemo.InventoryStore(workers);
        var initial = store.snapshot();
        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);

        try {
            List<Future<?>> jobs = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                final int index = i;
                jobs.add(pool.submit(() -> {
                    ready.countDown();
                    try {
                        start.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(e);
                    }
                    store.update(index, n(index + 1));
                }));
            }

            assertTrue(ready.await(30, TimeUnit.SECONDS));
            start.countDown();
            for (var job : jobs) {
                job.get(30, TimeUnit.SECONDS);
            }

            var latest = store.snapshot();
            assertEquals(8, latest.revision());
            assertEquals(n(36),
                PersistentInventoryDemo.total(latest));
            for (int i = 0; i < workers; i++) {
                assertEquals(n(i + 1),
                    PersistentInventoryDemo.at(latest, i));
            }
            // Reader holding version 0 still observes all zeros.
            assertEquals(BigInteger.ZERO,
                PersistentInventoryDemo.total(initial));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 20.3. Why Does the Multithreaded Test Need Latches?

If eight threads execute updates sequentially, a test can pass without ever triggering **CAS contention**. Using `ready` makes all eight tasks reach the starting line, and `start` lets them launch close together.

Still, **one passing concurrency test does not prove every interleaving**. Real guarantees come from immutable node design, `AtomicReference.compareAndSet`, and retry reasoning. Stress tests and model checking can expose subtle races, yet never replace API contracts.

### 20.4. Do Not Force GC with Brittle Assertions

A test like:

~~~java
// Do not use as reliable correctness proof:
// history.clear();
// System.gc();
// assertNull(weakReference.get());
~~~

is unreliable because `System.gc()` does not force immediate reclamation or deterministic timing. Instead, **prove reachability via the reference structure**, use profilers/heap dumps for retained memory, and benchmark allocations under retention policies.

## 21. Property-Based and Metamorphic Tests

A handful of 8-slot fixtures do not prove correctness for `n=1`, `n=3`, `n=31`, `n=1023`, or repeated update chains. Property-based testing generates **many operation sequences** and compares the persistent structure's outputs against **an independent reference model**.

### 21.1. A Simple Reference Model

In tests, use a mutable `BigInteger[] expected` as an oracle:

~~~text
for each operation set(index,quantity):
  expected[index] = quantity
  version = set(version,index,quantity)

for each i:
  assert at(version,i) == expected[i]

assert total(version) == sum(expected)
assert rangeSum(version,a,b) == sum(expected[a:b])
~~~

This is a great use of **local mutable state in tests**: we check the persistent implementation against a straightforward algorithm, **rather than calling `set` again to derive expected results**.

### 21.2. Checking All Old Versions Too

~~~text
history.add(version)
expectedHistory.add(copy(expected))

for random previous revision r:
  assert at(history[r],i) == expectedHistory[r][i]
~~~

If an implementation accidentally mutates a shared node, **older snapshots** can change; this test catches it. Comparing only the latest version is not enough to prove persistence.

### 21.3. Important Edge Cases to Cover

Properties should cover:

- Setting the exact same value twice: neither value nor revision changes in the demo implementation.
- Setting slot 0 and the last slot: catches interval-splitting bugs.
- Setting back to 0 after being positive: old version remains unchanged.
- Querying an empty range `[k,k)` returns 0.
- Querying `[0,n)` matches `total`.
- Setting on an old version creates a **new branch** without harming other branches.
- `BigInteger` values exceeding `long`: totals stay exact.
- Tree height stays near \(\log_2 n\) and new node count matches path length.

### 21.4. Shrinking Operation Sequences

If a long sequence triggers a bug, it can be shrunk down to:

~~~text
n = 3
v0 = empty(3)
v1 = set(v0, 2, 7)
v2 = set(v1, 0, 4)
assert at(v0,2) == 0
~~~

A tiny counterexample with **two updates and one old-version read** usually exposes node-mutation bugs far better than a log of a million steps. When generating inputs, constrain `index` to `[0,n)` and quantities to non-negative for valid paths; test out-of-domain errors separately.

### 21.5. Value-Based Update Laws

When considering **slot values alone**:

~~~text
at(set(v,i,x), i) = x
at(set(v,i,x), j) = at(v,j) when j != i
total(set(v,i,x))
  = total(v) - at(v,i) + x
~~~

These are strong equations for verifying path copying. However, `Version` has a `revision` field, so:

~~~text
set(set(v,i,x), i,y)
~~~

and

~~~text
set(v,i,y)
~~~

**can share the same slot values yet have different revisions**. Do not write a buggy property asserting that **full `Version.equals` always holds** when commit history is part of the metadata.

## 22. Performance Measurement: Separating Copy Cost, Allocation, and Retained Heap

To conclude whether a persistent structure outperforms full copying, measure **factors matching your workload**, not the wall-clock time of one isolated call.

### 22.1. Metrics to Collect

| Metric | Purpose |
| --- | --- |
| `get` latency | How much pointer chasing does the tree add compared to an array? |
| `set` latency with low contention | How much copying does path copying avoid? |
| `set` latency under contention | How many extra nodes do CAS retries allocate? |
| Allocation bytes/update | Heap churn during updates |
| Retained bytes/version | How does keeping history grow the heap? |
| Number of reachable nodes | Verifies structural sharing against the model |
| GC pause / throughput | How do many small objects affect the collector? |
| Range query latency | Does node sum metadata pay back its update overhead? |
| Snapshot lifetime p50/p95/p99 | Are requests or iterators holding versions too long? |
| Cold vs. hot cache locality | Is data contiguous in memory or scattered? |

### 22.2. Counting Nodes Does Not Replace Byte Profiling

`countNodes(v)` and `sharedNodes(a,b)` in the example **do not measure bytes**:

- Object headers/alignment vary by JVM.
- References may use compressed oops or another width.
- `BigInteger` allocates its own magnitude array and metadata.
- Objects can be optimized or scalar-replaced under JIT conditions.
- GC reserves heap regions even after objects become unreachable.

For real heap analysis, use **Java Flight Recorder (JFR)**, Java Mission Control, async-profiler for allocations (if supported), or heap dumps and dominator trees. Tools reflect one runtime environment and never replace algorithmic analysis.

### 22.3. Microbenchmarks Must Have Proper Lifecycles

If a benchmark runs once:

~~~java
long start = System.nanoTime();
var next = PersistentInventoryDemo.set(
    current, 3, BigInteger.ONE
);
long elapsed = System.nanoTime() - start;
~~~

the measurement is skewed by JIT warmup, CPU scaling, GC, allocation state, and measurement noise. It provides zero valid evidence for comparing designs.

In Java, **JMH** is the right choice for microbenchmarks with warmup, forks, scoped state, and allocation profiling. A comparative harness should vary:

~~~text
Benchmark A:
  full-copy List of n elements
  replace an arbitrary index, preserving old copy

Benchmark B:
  persistent segment tree with n slots
  set the same index and equivalent value

Independent variables:
  n = 32, 1,024, 65,536, ...
  update index = start, middle, end, random distribution
  retained versions = 1, 10, 1,000
  concurrency = 1, 4, 16 writers

Observations:
  ns/op; bytes/op; p95/p99; GC; retained heap
~~~

**Compare equivalent semantics.** If benchmark A copies an array while benchmark B maintains range sums and A does not—or one validates inputs while the other omits validation—the results will mislead. Separate **update cost**, **query cost**, and **extra feature cost**.

### 22.4. Do Not Let the Compiler Eliminate Results

Benchmarks must ensure computed values are consumed as JMH prescribes, such as via `Blackhole` or returned state. If the compiler proves outputs are unused, computation can be eliminated away, yielding artificially fast numbers unrelated to real workloads.

### 22.5. Tracking Version Span

In applications retaining history, monitor:

~~~text
current revision
number of retained versions
oldest retained revision
age of oldest snapshot held by active reader
number of inflight snapshot consumers
estimated shared/unique nodes
cache size and eviction rate
GC retained heap
~~~

Do not log **entire root objects** as metrics or tags just to observe them; instrumentation itself can retain object graphs or explode metric cardinality.

## 23. Retention Policies: How Many Versions Should Be Kept?

A persistent data structure **enables retaining versions**, but it does not decide how long to keep them. That is an **application policy**.

### 23.1. Common Options

| Policy | When Appropriate | Points to Watch |
| --- | --- | --- |
| **Latest only** | Read-heavy data, no undo needed | Readers holding an old snapshot remain valid |
| **Keep latest N versions** | Bounded undo/rollback | Clients may pin old versions even longer |
| **TTL-based retention** | Short-term audits, snapshot caches | TTL does not guarantee transaction safety |
| **Keep checkpoints** | History recompute/replay | Needs logs/deltas to reconstruct between checkpoints |
| **Memory/weight quota** | Variable-sized structures/versions | Weight must be measured or realistically estimated |
| **Pin by active readers** | Snapshots must live until requests finish | Needs explicit lease/release or clear lifecycle |
| **Persistent storage with own policy** | Legal audit history | Must never rely on heap GC |

### 23.2. Example Keeping Up to 20 Roots in a History

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

final class BoundedHistory<V> {
    private final int limit;
    private final Deque<V> versions = new ArrayDeque<>();

    BoundedHistory(int limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("limit <= 0");
        }
        this.limit = limit;
    }

    synchronized void remember(V version) {
        java.util.Objects.requireNonNull(version, "version");
        versions.addLast(version);
        while (versions.size() > limit) {
            versions.removeFirst();
        }
    }

    synchronized java.util.List<V> snapshotHistory() {
        return java.util.List.copyOf(versions);
    }
}
~~~

`BoundedHistory` is a **clearly bounded mutable wrapper**. It manages references to immutable roots without mutating data inside any root. `snapshotHistory()` returns a structurally unmodifiable list.

### 23.3. A Count Limit `N` Is Not an Absolute Heap Limit

Keeping 20 roots can still retain huge memory if each root holds a massive dataset. And if a caller already grabbed a root from history, removing that root from the `Deque` **does not make the old root vanish**: the caller still holds a reference, keeping reachable nodes alive.

To bound heap usage, consider:

- Actual size of each root graph.
- Number of active readers pinning snapshots.
- Caches, listeners, and iterators holding extra references.
- Update rate and nodes allocated per update.
- Cost of the retention policy and explicit reference release.

### 23.4. TTL Does Not Automatically Guarantee Freshness

Retaining old snapshots for 10 minutes and letting requests read them is a consistency/freshness choice. If financial data must reflect newly committed writes **immediately**, TTL does not replace a version protocol.

If a reader needs "as of revision R", the old snapshot remains valid even when current is `R+10`. If a reader needs "latest", it must read `current.get()` at the designated boundary.

### 23.5. Long-Running Readers

A reader might run as follows:

~~~text
T0: snapshot = store.snapshot()  // holds revision 10
T1: writer updates 100 times     // current reaches 110
T2: reader still computes over revision 10
T3: reader finishes, reference goes out of scope
~~~

This resembles **snapshot isolation** at a simple immutable-data layer, yet a database transaction also involves commit rules, conflicts, visibility, and wider datasets. Applications must define:

- Deadlines/timeouts for readers.
- Whether processing stale data to completion is allowed.
- Whether to abort/retry if overly stale.
- When to release any `Future`, iterator, context, or listener holding snapshots.

## 24. Multi-Version Snapshots, MVCC, Event Sourcing, and Database Persistence

Related concepts, yet **not synonymous**.

### 24.1. Persistent Data Structures

A new root is **a distinct value**, constructed by sharing immutable nodes with older roots. Only reachable roots remain in heap memory.

### 24.2. MVCC (Multi-Version Concurrency Control)

A database can retain multiple record versions so transactions read **snapshots at logical timestamps**. Beyond immutable values, MVCC also requires:

- Visibility and transaction rules.
- Conflict detection and commit semantics.
- Vacuum/garbage collection or version cleanup.
- Change history / row versions stored on disk, not just heap.

An in-memory persistent tree can model snapshots, yet **does not automatically become a full transactional MVCC engine**.

### 24.3. Event Sourcing

Event sourcing persists an **event stream** and reconstructs state via folding:

~~~text
state0
  -- Event1 --> state1
  -- Event2 --> state2
  -- Event3 --> state3
~~~

A system may use **persistent values as intermediate states**, yet an event log is distinct: it requires event schemas, ordering, replay, idempotency, and durable storage.

Storing only the current root without an event log **does not give you an event history**. Storing only an event log without snapshots makes replaying long histories slow; checkpoints/snapshots are a separate optimization.

### 24.4. Database Persistence

Serializing `Version` to file/DB requires:

- Format schema and schema versioning.
- Rules for whether to serialize shared nodes or flatten the dataset.
- Atomic commits and crash recovery.
- Data bounds, access control, and legal retention.

Do not confuse **FP-level node persistence** with **durable storage**. A process using persistent structures without disk writes still loses all state when the JVM exits.

## 25. Compaction, Rebuilding, and Memory Growth Curves

A persistent tree retaining only the current root **needs no "compaction" due to update count**: the structure has `n` leaves and \(O(n)\) nodes after every update as long as the algorithm preserves balance.

**Compaction** matters in other designs:

- **Delta chains:** new versions store only an edit list atop the prior version, forcing lookups through many deltas.
- **Tombstones:** logical deletes leave markers that bloat the structure.
- **Sparse update logs:** obsolete update records still retained.
- **History/checkpoints:** keeping every root, event, or snapshot too long.
- **Caches:** missing eviction lets memory grow with inputs/versions.

### 25.1. Delta Chains vs. Path Copying

~~~text
Delta-chain version:
  v100 -> delta100 -> v99 -> ... -> v0
  Looking up a key may inspect many deltas.

Persistent balanced tree:
  v100 -> balanced root100
  Lookup follows tree height ~log n,
  without walking 100 previous versions.
~~~

Path copying does not form a chain "walking backward from the latest version to the first" like a delta log. Each new version points directly to a root representing **the complete current structure**, sharing older subtrees.

### 25.2. When to Flatten / Checkpoint?

With delta chains, periodically merging deltas into a full snapshot cuts lookup cost. With event logs, checkpoints allow replaying from the latest checkpoint.

Trade-off:

~~~text
Frequent checkpoints:
  + Fast reads/replays
  - More memory/storage and snapshot-creation cost

Sparse checkpoints:
  + Fewer writes
  - Slower replay/lookup, longer chains retained
~~~

A retention design must measure the **entire lifecycle** (create, read, hold, reclaim), not just one update's cost.

### 25.3. Snapshots Retaining Sensitive Data Longer Than Intended

If an old version still contains personal data deleted from newer versions, structural sharing or version retention can keep that old data reachable. This affects **data-deletion policies, retention caps, and privacy compliance**.

GC reclaims only unreachable objects; it is not a compliance proof that data was erased across every cache, backup, and store. When erasure is required, audit **all retention roots and storage systems**, not merely calling `history.clear()`.

## 26. Structure Selection Rules by Access Pattern

| Workload | Option to Consider First | Trade-Offs |
| --- | --- | --- |
| Dozens of elements, rare updates | `List.copyOf` from a copy | Easy to understand; O(n) copy usually fine |
| Frequent prepends/stacks/undo | Persistent linked list | O(1) prepend, O(n) random index |
| Random indexing, many immutable versions | Persistent vector trie | Shallow path copying; node/chunk overhead |
| Dynamic map keys, many snapshots | HAMT / persistent map | Hash/equality/collisions, memory overhead |
| Point updates and range-sum queries | Persistent segment tree | O(log n) update/range; fixed index domain |
| Range queries or sorted keys | Persistent balanced BST | Needs balancing and comparator contract |
| Very read-heavy, rare writes, safe iteration | `CopyOnWriteArrayList` | Every write copies O(n) backing array |
| Single-pass stream, no history needed | Local mutable buffer then freeze | Simpler structures, watch aliasing |
| Large, write-heavy dataset, few historic reads | Mutable index with transactions/locks | Saves allocations, raises concurrency complexity |
| Durable cross-process audit trail | Database / event log + snapshots | Dedicated persistence/recovery & version protocol |

**Rule of thumb:** choose based on *what is read, what is updated, how long versions live, who retains references, and consistency/performance needs*. Do not pick a persistent collection merely because "functional" is in the module name.

### 26.1. A Functional Core Can Still Use Local Mutable Buffers

~~~java
static List<String> normalizedSnapshot(List<String> names) {
    List<String> local = new java.util.ArrayList<>();
    for (String name : names) {
        local.add(name.strip().toUpperCase(java.util.Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

This can be **pure by value** when `names` is stable, `String` elements are non-null, and there is no external state. Mutating `local` **never leaks** and can outperform building intermediate persistent lists when only the final output is needed.

### 26.2. When Keeping Many Versions for Concurrent Reads

Combining persistent collections with `AtomicReference<Version>` allows **readers to traverse without update locks**, as each reader holds an immutable root. Writer commits still require a CAS/lock protocol and must manage conflicts, contention, and retry allocations.

### 26.3. Avoid Treating Data Types as Silver Bullets

- `record` is not automatically deeply immutable.
- `List.copyOf` is not an atomic snapshot if the source is mutated concurrently without sync.
- `ConcurrentHashMap` does not make mutable keys/values immutable.
- `AtomicReference` does not automatically resolve business conflicts.
- `WeakReference` does not guarantee immediate GC.
- Persistent trees do not automatically persist to a database.

Each tool solves **one class of problems**; the rest still demand explicit contracts and tests.

## 27. Misconceptions and Design Pitfalls to Avoid

| Misconception or Mistake | Consequence | Correct Understanding / Fix |
| --- | --- | --- |
| "Immutable means zero new object allocations." | Failing to budget heap/GC | Immutability usually needs new values; measure allocations |
| "Every immutable update requires a full copy." | Missing structural sharing | Persistent trees/vectors allocate nodes only along paths |
| "Structural sharing makes every update O(1)." | Choosing wrong data structure | Complexity depends on operation, height, branching |
| "Persistent means persisted to disk." | Losing data on process restart | Separate durable storage/persistence needed |
| "`record` is deeply immutable." | Nested Map/List/array still mutates | Defensive copy and immutable elements |
| "`Collections.unmodifiableList` is a snapshot." | View reflects source mutations | Use `List.copyOf` or value snapshots |
| "`List.copyOf` deep-copies every element." | Nested mutations alter outputs | Convert mutable elements to value objects |
| "`List.copyOf` always allocates a new array." | Skewed allocation assumptions | API may reuse already-immutable collections |
| "Shallow-copying `byte[]` preserves old bytes." | Mutable array changes | Clone arrays at ownership boundaries |
| "All shared nodes are safe because fields are `final`." | Holding references to mutable children | Ensure sufficient model depth of immutability |
| "Keeping 10 roots costs only 10 references." | Heap retains millions of nodes | Analyze reachable object graphs |
| "Structural sharing duplicates the whole tree per version." | Overestimating memory footprint | Count distinct nodes and shared subtrees |
| "Dropping an old root triggers immediate GC." | Flaky tests/monitoring | Only makes objects eligible; timing depends on collector |
| "GC might reclaim subtrees still used by current root." | Misunderstanding sharing | Shared reachable nodes remain alive |
| "`history.clear()` deletes all snapshots." | Iterators/closures/requests retain them | Audit all other reference roots |
| "`WeakReference` is a reliable retention policy." | Versions disappear unpredictably with GC | Use explicit version limits, TTLs, or leases |
| "An immutable snapshot is always the newest data." | Readers act on stale revisions | Separate consistency from freshness |
| "`AtomicReference` makes all business updates right." | Unwanted last-writer-wins overwrites | Use conflict / `expectedRevision` protocols |
| "CAS retries cost no memory." | Heap churn under contention | Measure failed attempts and allocations |
| "CAS is always faster than `synchronized`." | Misguided optimization under contention | Benchmark under actual workload |
| "A no-op `set` must always mint a new version." | Unnecessary loss of sharing | APIs may retain version when value is unchanged |
| "Binary search trees are always O(log n)." | Skewed BST degrades to O(n) | Needs balancing or fixed range splitting |
| "Keys can stay mutable because the map is persistent." | Broken `hashCode`/`equals` | Keys/values need stable value semantics |
| "Scanning a persistent tree is O(log n)." | Misjudging export costs | Materializing/scanning all items remains O(n) |
| "Node count equals heap bytes." | Missing headers / `BigInteger` sizes | Use heap profiler/JFR and retained bytes |
| "Version retention has no privacy impact." | Deleted data persists in old snapshots | Define system-wide data retention/deletion lifecycles |
| "Path-copy trees need compaction every 100 updates." | Unnecessary work | Current tree holds O(n) nodes under balance invariants |
| "`Stream.toList()` alone gives an atomic snapshot." | Concurrent source mutation inconsistency | Lock/transaction/publish snapshots properly |
| "One single-run benchmark proves which structure is faster." | Distorted by JIT/GC/locality | Use JMH with real data and metrics |
| "Mutable buffers are banned in FP." | Extra allocations or awkward code | Contained local mutation without leaks can fit |

### 27.1. Ask the Right Questions During Code Review

Instead of merely asking "is it immutable?", ask:

> **Which values are truly immutable, which objects are shared across versions, who still holds old roots, and how much data must be allocated/retained when one value changes?**

Answering those four questions with object graphs and invariants catches many memory, concurrency, and value-semantics bugs before large-scale rollout.

## 28. Practice Exercises with Solutions

### Exercise 1 — New Value from a List

A `List<String>` has 100 elements; we use `new ArrayList<>(old)`, `set(50,...)`, and `List.copyOf(...)`. What is the copy complexity?

**Solution:** \(O(n)\) time and \(O(n)\) new reference slots, even when changing one element. With 100 elements, the cost is typically small and the design is completely reasonable.

### Exercise 2 — View vs. Snapshot

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");
~~~

**Question:** What is `view.size()`?

**Solution:** `2`, because the view reflects the backing list. It is not an immutable snapshot independent of the source.

### Exercise 3 — Copied Structure with Mutable Elements

~~~java
MutableItem item = new MutableItem(2);
List<MutableItem> copied = List.copyOf(List.of(item));
item.quantity = 9;
~~~

**Solution:** `copied.get(0).quantity` can become `9`. `List.copyOf` does not deep-copy `item`. For a true snapshot, construct immutable `ItemValue(quantity)` records from the source under a consistent protocol.

### Exercise 4 — Record Holding a Byte Array

~~~java
record Bytes(byte[] bytes) {}
~~~

**Question:** Is `Bytes` deeply immutable?

**Solution:** No. The constructor keeps the array reference, and the accessor returns the mutable array. Clone on entry and exit, or use an immutable bytes abstraction that never leaks aliases.

~~~java
record SafeBytes(byte[] bytes) {
    SafeBytes {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

**Limitation:** arrays in a record still use default `equals`/`hashCode` by array identity, **not byte-by-byte content comparison**. If `SafeBytes` must be a **value object with content equality**, override `equals`/`hashCode` using `Arrays.equals`/`Arrays.hashCode`, or choose a type with appropriate value semantics.

### Exercise 5 — Sharing a List Tail

A persistent cons list has 10 nodes; prepend one new node at the head. How many nodes are new and how many are shared?

**Solution:** One new node for the head, and 10 existing nodes shared in the tail, assuming immutable elements. Prepend is \(O(1)\).

### Exercise 6 — Replacing the k-th Element of a Linked List

In a persistent singly linked list, replace the element at position `k` from the head. Why is it not O(1)?

**Solution:** The prefix from the head down to `k` must be rebuilt to attach to the immutable tail. This allocates \(O(k+1)\) new nodes; near the end of the list, that approaches \(O(n)\).

### Exercise 7 — Persistent Tree and Path Copying

A balanced tree has 8 leaves; replace one leaf. How many nodes are new in the case study?

**Solution:** 4 nodes: the leaf, two intermediate ancestor nodes, and the root. 11 of the 15 old nodes are shared with the new version.

### Exercise 8 — 8-Slot Tree Retaining Two Versions

`v0` has 15 nodes; `v1` creates 4 new nodes and shares 11. If both `v0` and `v1` are retained, how many **distinct nodes** exist?

**Solution:** \(15+4=19\), not \(15+15=30\).

### Exercise 9 — Retaining Three Versions

`v0 -> v1 -> v2`, where each update replaces one slot in an 8-leaf tree and allocates 4 new nodes. Retain all three roots. Total distinct nodes?

**Solution:** \(15+4+4=23\), assuming each update builds a new 4-node path as in the example. Shared nodes are counted only once.

### Exercise 10 — Keeping Only Latest

An application keeps current `v2` and drops all references to `v0` and `v1`. Must shared nodes be "repaired" for GC to reclaim old versions?

**Solution:** No. Shared nodes still used by `v2` stay alive; old-only nodes become GC-eligible once no other roots, closures, or iterators reference them. The collector needs no changes to `v2`.

### Exercise 11 — Why Can a Small `List<Version>` Use Lots of Memory?

Can a list of 10 root references hold gigabytes of data alive?

**Solution:** Yes, because each root can anchor a huge **object graph**. Retained heap measures all reachable objects, not just the size of the container holding the roots.

### Exercise 12 — Closure Retaining an Old Version

~~~java
Supplier<Long> s = () -> oldSnapshot.revision();
~~~

**Question:** Once `oldSnapshot` is no longer directly used in the outer scope, can the lambda keep the snapshot alive?

**Solution:** Yes. The closure captures a reference to `oldSnapshot`, keeping the entire reachable graph alive. If only the revision is needed, capture `long revision = oldSnapshot.revision()` and return that primitive instead of capturing the snapshot object.

### Exercise 13 — Iterators and Retained Nodes

An iterator is created on version `v10` and stored in a global field. Can that keep the old snapshot from being GC'd even after `v10` is removed from history?

**Solution:** Yes, if the iterator retains root or subtree references. Check the implementation, manage iterator lifecycles, and clear unused references.

### Exercise 14 — Checking with `System.gc()`

Why should you not assert that old versions were collected immediately after calling `System.gc()`?

**Solution:** `System.gc()` guarantees no specific collection outcome, and collection timing varies by JVM and collector. Use reachability analysis, heap profilers, and retention policies instead of GC-timing assertions.

### Exercise 15 — CAS and Lost Updates

Two threads both read `v0`, compute `v1A` and `v1B`, and call `current.set(...)` without checking the version. What is the risk?

**Solution:** The second writer can overwrite the first writer's root, losing an update. `compareAndSet(v0, newVersion)` lets one succeed; the other must retry from current or report a conflict.

### Exercise 16 — CAS and Business Conflicts

A client reads quantity 5 at revision 10 and decides to set 7 if it is still 5. Meanwhile, another client sets 9 at revision 11. Should auto-retrying `update(index, 7)` be used?

**Solution:** Not if the requirement is **to update only against the version that was read**. Use `updateIfRevision(10, index, 7)` or a protocol checking conditions against current values, returning a conflict if the revision changed.

### Exercise 17 — No-Op `set`

A slot currently holds 7; we call `set(slot, 7)` in the demo. Do revision or root change?

**Solution:** No. `setNode` returns the existing leaf, ancestors see unchanged child references and return existing nodes, and `set` returns the exact same `Version` object. This is an implementation choice, not a mandatory law of all version models.

### Exercise 18 — Range Query

A version has slots `[0, 0, 0, 7, 0, 4, 0, 0]`. What is `rangeSum(v, 3, 6)`?

**Solution:** `7+0+4 = 11` over half-open interval `[3,6)`, including indices 3, 4, and 5, excluding 6.

### Exercise 19 — Empty Range

What is `rangeSum(v, 4, 4)` under the half-open contract?

**Solution:** `0`. There are no elements in `[4,4)`.

### Exercise 20 — Huge Quantities

Two slots each hold \(10^{50}\). Why use `BigInteger` for totals?

**Solution:** Their sum is \(2\times10^{50}\), overflowing `long`; `BigInteger` preserves exact integer sums. Yet arithmetic and memory still scale with bit length, so systems should still enforce reasonable limits.

### Exercise 21 — Old and New Versions

`v1=set(v0,3,7)`, `v2=set(v1,3,0)`. Does `v2` have the same slot values as `v0`? Must `v2.equals(v0)` be true?

**Solution:** Same slot values, yet different revisions (`v2` has revision 2, `v0` has revision 0), so **record equality need not hold**. Distinguish domain state from history metadata.

### Exercise 22 — Persistent Vector

With branching factor 32, how does tree height scale?

**Solution:** Roughly \(O(\log_{32} n)\), not \(O(n)\). Each update copies nodes along the path, with each node possibly copying a fixed-size child array.

### Exercise 23 — HAMT Collisions

Why does poorly distributed `hashCode` degrade HAMT performance?

**Solution:** Distinct keys collide on hashes and require searching collision nodes/buckets. `hashCode`/`equals` calls also carry cost; never claim every HAMT operation is O(1) regardless of input.

### Exercise 24 — AVL vs. Unbalanced BST

Does path copying on an unbalanced BST with ascending key insertions keep `set`/`get` at O(log n)?

**Solution:** No. The tree can skew into a chain of height \(n\), degrading lookup/update to O(n). Balancing or fixed interval partitioning is needed to bound height.

### Exercise 25 — `CopyOnWriteArrayList`

A `CopyOnWriteArrayList` holds 100,000 elements, handles heavy reads, and gets 1,000 writes/sec. What are the risks?

**Solution:** Each write copies an O(n) backing array, creating heavy allocation/copy churn; snapshot iterators can also retain old arrays. Measure read/write ratios and consider persistent maps/vectors or other synchronized mutable structures.

### Exercise 26 — Long Delta Chains

A version holds a `delta` and a pointer to the previous version; after 10,000 updates, how many steps can a key lookup take if walking back to the base?

**Solution:** Up to O(10,000) steps, or O(v) in the number of deltas. Checkpointing/compaction may be needed. A path-copied persistent balanced tree **does not suffer lookup cost linear in version count** like that.

### Exercise 27 — Compaction in a Path-Copy Segment Tree

Keeping only the current root, with every update preserving a balanced tree of `n` leaves: after one million updates, does the current root point to a million times more nodes than initially?

**Solution:** No. One current root still reaches `2n-1` nodes in the case study. Old-only nodes become GC-eligible if unreferenced elsewhere. **Cumulative allocations** may be high, while **current live graph size** stays O(n).

### Exercise 28 — Snapshot Consistency vs. Freshness

A thread reads snapshot revision 10 while current is already 11. Is snapshot 10 "corrupted"?

**Solution:** No; it can be completely **consistent for revision 10**. However, if the request requires the newest committed value, that snapshot is **stale** under the freshness contract. Those are two separate requirements.

### Exercise 29 — Structural Sharing and Sensitive Data

A new version deletes a piece of personal data, yet history still retains the old version. Is that data automatically removed from the heap?

**Solution:** No; the old root keeps nodes holding old data reachable. You need retention policies, root deletion/eviction, and an audit of all related caches, logs, backups, and stores. GC never guarantees synchronized erasure across all copies of data.

### Exercise 30 — Choosing Structures for a System

An application manages 200,000 configuration keys, updates a few keys per minute, and requires each request to hold a consistent snapshot during processing. What approach should be considered?

**Solution hint:** A **versioned immutable snapshot** published via `AtomicReference`, backed by a **persistent map/HAMT** or path-sharing structure, can avoid full copying on every update; callers grab one root per request. Measure memory, hash cost, retention, reader lifetime, and invalidation policies. If updates are extremely rare, full `Map.copyOf` may already be simple enough. There is no single right answer before benchmarking and checking consistency requirements.

## 29. Design and Review Checklist for Multi-Version Immutability

### 29.1. Value Semantics

1. **Which data must truly be immutable?** Collection structure only, or elements too?
2. **Are any mutable `List`, `Map`, array, or date objects inside records or shared nodes?**
3. **Are aliases exposed via getters, iterators, or callbacks?**
4. **Is defensive copying applied on both protected inputs and outputs?**
5. **Is equality defined by value or by identity?**
6. **Do keys and cached values keep stable hashes/equality across their lifetime?**
7. **Does an update leave observable old versions intact?**
8. **Does the version protocol distinguish no-op updates from real changes?**
9. **Is each version a self-contained root, or a delta dependent on prior history?**
10. **Are FP persistence and durable storage kept distinct?**

### 29.2. Time and Memory Cost

11. **What is the O(n) cost of a full copy?** Copying values or references?
12. **Which branches does structural sharing reuse, and how many new nodes are created?**
13. **Is tree height guaranteed to stay O(log n)?**
14. **Is the O(n) cost of scanning/serializing the full dataset accounted for?**
15. **Are node overhead, pointer chasing, and CPU cache locality weighed?**
16. **Are allocation rate and retained heap tracked separately?**
17. **Has it been measured at realistic data sizes, read/write ratios, and concurrency?**
18. **Are JMH/profilers used properly instead of a single `nanoTime` measurement?**
19. **Do failed CAS retries substantially increase allocation/GC?**
20. **Are O(n) diagnostic helpers kept off the hot path?**

### 29.3. Version Lifetime

21. **Who retains old roots?** History, caches, closures, iterators, futures, `ThreadLocal`s?
22. **Are there N/TTL/weight caps and clear snapshot-pinning conditions for active readers?**
23. **Does dropping an old root from history actually make it unreachable?**
24. **Is it understood that GC timing is not guaranteed to be immediate?**
25. **Is there a memory budget for multiple concurrent readers holding older versions?**
26. **Are metrics tracked for retained versions, oldest age, heap, and GC?**
27. **Is compaction needed if delta chains or tombstones are used?**
28. **Is the lifecycle of sensitive data in old versions handled properly?**
29. **Is in-memory version retention separated from database backup/log retention?**
30. **Is it specified when an old version remains valid for a request?**

### 29.4. Concurrency and Domain Correctness

31. **Are shared nodes and elements published safely?**
32. **Does each reader acquire a single root for its entire computation?**
33. **Do writers use CAS/locks to avoid lost updates?**
34. **Do CAS failures retry from the newest root and recompute the pure update?**
35. **Are auto-retrying `set` calls separated from expected-version conflict checks?**
36. **Is version wraparound or silent overflow prevented?**
37. **Are invalid inputs (out-of-bounds index, negative quantity, excessive size) rejected?**
38. **Are concurrent updates and old snapshot preservation covered by tests?**
39. **Are parallel branches from the same base version tested for non-interference?**
40. **Are effectful operations (publish, persist, audit, evict) explicitly separated?**

## 30. Summary: Effective Immutability Manages Both Value *and* Lifecycle

**Immutable data** makes pure functions and multithreaded reasoning simpler: a computation on `Version v7` always reads **the same snapshot value**, safe from other writers mutating active nodes. Yet immutability **does not imply that creating new versions costs zero CPU, memory, or GC**.

~~~text
                    INITIAL DATA
                         |
                         v
                  IMMUTABLE ROOT v0
                         |
                set(index,newValue)
                         |
                         v
              PATH COPYING (O(log n))
               /                    \
        NEW NODES              SHARED NODES
               \                    /
                \                  /
                  IMMUTABLE ROOT v1
                         |
                         v
                 SNAPSHOT READERS
                /                \
           reader v0           reader v1
                \                /
                 \              /
                 RETENTION POLICY
                 who keeps roots?
                         |
                         v
               GC REACHABILITY
              old-only nodes may
              become collectable
~~~

**Full copying** can be a wise choice for small lists and read-heavy data; it keeps implementations simple and cache locality strong. **Structural sharing** can cut per-update cost from \(O(n)\) to roughly \(O(\log n)\) on balanced trees, yet introduces pointer indirection, small allocations, and retention complexity. **Old version lifetime** depends on the reference graph: history, caches, iterators, closures, or long-running requests can keep old-only nodes alive longer than intended.

A sound design must simultaneously answer three questions:

1. **Value correctness:** old versions stay immutable; shared elements have no mutable aliases.
2. **Cost correctness:** copy work, allocations, retained heap, locality, and contention have been measured.
3. **Lifecycle correctness:** who holds roots, when they are released, which snapshots may be stale, and when durable persistence or history cleanup is required.

**Practical rule:** choose structures according to *operation shape and the number of versions actually needed*, share structure across already-immutable value subparts, publish roots through thread-safe protocols, and enforce retention policies at the state-management boundary. That captures the **reasoning benefits of functional programming** while keeping control over **copying cost, old version lifetime, and real JVM resources**.

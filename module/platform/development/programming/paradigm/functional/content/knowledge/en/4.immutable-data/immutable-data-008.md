# Persistent Data Structures and Structural Sharing

## Learning Objectives

A question that arises very early when learning **immutable data** is: *"If we do not modify an existing array or tree, must every change copy all the data?"* For a small list, an expression like `[...items, item]` or `Map.copyOf(...)` can be simple enough. However, with edit histories, multiple versions of the same configuration, or a large dataset where only a small part changes, copying everything at each step can become a substantial cost.

**Persistent data structures** solve this problem by allowing **old versions to remain usable** after each update operation, while the new version **reuses the unchanged parts** of the old structure. The core technique is **structural sharing**: creating new nodes only along the path that needs to change, instead of cloning the entire data graph.

This lesson belongs to the **Immutable Data** chapter in the **FUNCTIONAL_PROGRAMMING** module. It connects directly to **pure functions, immutability, composition, recursion, memory/performance trade-offs, application state, and concurrency**. You will see why persistent data structures are useful for a pure computation core, while also understanding their real limits: node allocations, cache access, garbage collection, tree depth, and nested mutable objects.

After this lesson, you will be able to:

1. Distinguish **persistent data structure**, **immutable data**, **on-disk durability**, **snapshot**, and **copy-on-write**.
2. Explain how **path copying** preserves old versions using reference diagrams and value examples.
3. Analyze **cons list**, search trees, balanced trees, **bit-partitioned vector tries**, and **HAMTs** at the conceptual model level.
4. Estimate read/update complexity, newly allocated nodes, and the cost of retaining multiple versions.
5. Understand why **shallow immutability** is insufficient when elements are objects that can be mutated via aliases.
6. Implement add, lookup, and update operations for a simple persistent list and persistent BST in Java 17.
7. Verify **non-interference** (not mutating old versions), consistency of the new version, and proper sharing of unchanged branches.
8. Recognize the limits of an **unbalanced BST** and why production libraries use balanced trees/tries.
9. Analyze practical applications: undo/redo, version history, state snapshots, branch/fork, reducers, and caches.
10. Use **`AtomicReference`/CAS** to publish immutable snapshots without placing side effects inside retry callbacks.
11. Know when to use immutable data, **local mutable builders**, or library persistent structures.
12. Design fair measurements to compare path copying against full copying without fabricating performance numbers.

> **Environment:** Examples use **Java 17+**. The complete program in this lesson uses only the JDK and intentionally implements an **unbalanced BST** so learners can observe node sharing; it **does not replace** an optimized, balanced persistent map with hash/comparator guarantees. For benchmarking, the JMH snippet is only a code template requiring JMH setup. No real-world speed numbers are guessed or reported in this lesson.

## 1. "Persistent" Does Not Mean "Written to Disk"

The term *persistent* has two usages in software engineering that are easily confused:

- **Data structure persistence:** an update operation produces a **new version** while the old version remains usable in memory.
- **Storage durability:** data survives crashes/restarts because it is written, synced, and recovered from durable storage media.

In this lesson, **persistent data structure** uses the **first** meaning.

```text
v0 = initial state
v1 = update(v0, ...)
v2 = update(v1, ...)

v0, v1, and v2 remain usable as long as references hold them.
```

There is no promise that `v2` automatically survives after the JVM exits. Long-term storage requires separate **serialization, database/file persistence, logs/transactions, and recovery procedures**.

### 1.1. Three Related but Distinct Concepts

| Concept | Core Guarantee | Does Not Automatically Guarantee |
| --- | --- | --- |
| Immutable value | Meaningful state of **that value** cannot change through API/contract | Producing new versions or disk storage |
| Persistent data structure | "Update" operations preserve the old version and return a new structure | Zero allocations or automatic lifetime management |
| Durable storage | Data survives restarts/crashes per storage contract | Every change produces an in-memory immutable value |

For example, `List.of("A", "B")` rejects additions via `add`; it is an unmodifiable list. Yet that Java List API **does not provide a persistent append working via path copying**. To update, we either construct another list or use a library with a persistent contract.

### 1.2. Why Can the Name "Persistent" Be Misleading?

"Persistent" here describes that **the old copy is not erased by updates**, not that "nodes are never garbage collected". Once no references remain from any root, the JVM can fully reclaim unreachable nodes.

## 2. The Problem: Multiple Versions of One State

Suppose an application holds configuration:

```text
Config v0:
  theme = "light"
  fontSize = 14
  notifications = true

Config v1:
  theme = "dark"
  fontSize = 14
  notifications = true
```

If the data is a flat object with three fields, creating a new copy is negligible. Real configurations, however, can contain tens of thousands of entries across many subtrees holding roles, permissions, preferences, policies, and feature flags.

If changing `theme` copied **every branch** each time, total time and temporary memory could grow large. If we only create new objects along the path to `theme` and **reuse** the remaining branches, each version is lighter in newly allocated nodes.

### 2.1. The Pure Update Model

```java
NewState next = previous.withTheme("dark");
```

Semantically:

\[
update : (State, Change) \rightarrow State
\]

Not:

```java
previous.setTheme("dark"); // Mutates the previous object itself.
```

A pure transformation core returns a new state, enabling comparison, rollback, or replay on demand.

### 2.2. Benefits for Reasoning

With preserved versions:

- A debugger can retain a snapshot just before a failing step.
- A test can assert on both `before` and `after` without restoring old data.
- Undo can reselect an earlier root.
- A task reading a snapshot will not see mid-flight updates **if the entire shared data graph is also immutable**.
- Historical branches can evolve independently from the same base.

### 2.3. Not Every Place Needs Version Retention

A pipeline producing only a single final output can use a local mutable builder and return a snapshot. Persistent data structures deliver greater value when you need **coexisting versions, repeated small updates, branching, or sharing across parts of a program**.

## 3. Structural Sharing: Sharing Nodes Instead of Copying the Whole Tree

Picture a tree:

```text
Version v0:

          A
        /   \
       B     C
      / \   / \
     D   E F   G
```

To replace value `E` with `E'`, a persistent structure **does not mutate E in place**. It can create:

```text
Version v1:

          A'             (new node)
        /    \
       B'     C          (C is shared with v0)
      /  \
     D    E'             (D is shared, E' is a new node)
```

Meanwhile, `v0` still retains:

```text
v0.root = A → B → E
v1.root = A' → B' → E'
```

Branches `C` and `D` can be the **exact same physical objects** in both versions. Because they are immutable, there is no risk of the new version altering data the old version is reading.

### 3.1. Reference-Sharing Diagram

```mermaid
flowchart TD
    R0["v0 root: A"] --> B0["B"]
    R0 --> C["C (shared)"]
    B0 --> D["D (shared)"]
    B0 --> E["E"]

    R1["v1 root: A'"] --> B1["B'"]
    R1 --> C
    B1 --> D
    B1 --> E1["E'"]
```

Arrows here represent references to child nodes. Pointing together to `C` and `D` **is safe as long as nodes and all shared values never mutate**.

### 3.2. The Path-Copying Rule

Updating a node at depth `h` typically does:

1. Find the path from the root to the location to change.
2. Construct a new node at that location.
3. Walk back up and build copies of each ancestor along the path.
4. For each new node, reuse references to **all unchanged child branches**.
5. Return the new root; leave the old root untouched.

The number of new nodes is proportional to **the path length to the updated position**, not necessarily to **the total number of nodes in the tree**.

### 3.3. Structural Sharing Is a Technique, Not a Single Data Type

Linked lists, balanced trees, vector tries, HAMTs, and ropes/finger trees use different sharing strategies. No single algorithm makes every `append`, `remove`, and `lookup` equally fast.

## 4. Solving the Smallest Case: Persistent Singly Linked List

A singly linked list has the form:

```text
A → B → C → ∅
```

Each node stores `value` and a `next` reference.

### 4.1. Prepending at the Head in O(1)

Starting from the list:

```text
v0: A → B → C → ∅
```

Create a new node `X` whose `next` points to the head of `v0`:

```text
v1: X → A → B → C → ∅
        ↑
v0 ─────┘
```

No need to copy `A, B, C`. **Prepend/cons** allocates only one new node and one new root reference.

\[
T_{\text{prepend}}=O(1),\qquad \text{new nodes}=O(1)
\]

### 4.2. Tail Is Also O(1)

To get the tail of `v1`, simply keep the reference starting at `A`:

```text
tail(v1) = v0 = A → B → C → ∅
```

No need to delete `X` or copy the remaining three nodes.

### 4.3. Replacing an Element in the Middle Must Copy the Prefix

Changing `B` to `b` in list `A→B→C`:

```text
v0: A  → B  → C → ∅
v2: A' → b' ────↑
```

We must create `A'` and `b'` so the old nodes remain unchanged. Node `C` and the tail after it are shared.

For 0-based index `k`:

\[
T_{\text{replaceAt}(k)}=O(k+1)
\]

and the number of new nodes is typically `k+1`, if the value actually differs under the equality policy.

### 4.4. Appending on a Singly Linked List

To append to the **end** of an immutable singly linked list, the entire path from head to tail must be recreated:

```text
v0: A → B → C → ∅
v3: A'→ B'→ C'→ D → ∅
```

`append` costs `O(n)` in this simple representation. Hence **a persistent list does not automatically satisfy every use case of an `ArrayList`**.

## 5. Operation Complexity Depends on Representation

An immutable list can have an implementation strongly favoring the head while being unsuitable for random access.

| Operation | Persistent Singly Linked List | Conventional Mutable Array |
| --- | --- | --- |
| Get head element | O(1) | O(1) |
| Prepend at head | O(1), one new node | Typically O(n), must shift elements |
| Get tail | O(1), shares suffix | May be a contract view or require copying |
| Access index k | O(k) | O(1) |
| Replace element k keeping old copy | O(k), copies prefix | Needs a separate copy to keep both versions |
| Append at end keeping old copy | O(n) | Copy data or use another structure |
| Traverse all elements | O(n) | O(n), typically different locality |

For a mutable array, if **keeping old versions is unnecessary**, writing `arr[k]=x` is O(1). If an unmodifiable old snapshot is required, copying the array first costs O(n). Thus, when comparing timing, compare **under the same snapshot requirements**, not a persistent update against an in-place update that discards history.

### 5.1. Complexity Does Not Tell the Whole Performance Story

An O(log n) operation with heavy pointer indirection can be slower than copying a small O(n) array due to cache locality. Big-O describes growth with `n`, not constant factors, allocations, GC, or latency at `n=20`.

### 5.2. Recursion Stack Depth

Writing `replaceAt` recursively is natural for linked lists, but if `k` is huge, Java does not guarantee *tail-call elimination*. There is a risk of `StackOverflowError`. For very deep structures, use an iterative algorithm where appropriate or pick another data structure.

## 6. Persistent Trees: Copying the Path from Root to Modified Node

A binary search tree (**BST**) obeys the rule:

```text
all keys in left < key(root)
all keys in right > key(root)
```

Example:

```text
        10
      /    \
     5      15
    / \
   3   7
```

Updating the value at key `5`:

```text
v0: root(10) → left(5), right(15)
v1: root'(10) → left'(5), right(15)  ← reuses right
```

Nodes `3`, `7`, and the entire `15` subtree do not change; they can be shared.

### 6.1. Replacing a Value

A pure implementation in pseudocode:

```text
put(node, key, value):
  if node = null:
    return NewNode(key, value, null, null)

  if key = node.key:
    return NewNode(node.key, value, node.left, node.right)

  if key < node.key:
    return NewNode(
      node.key, node.value,
      put(node.left, key, value),
      node.right  // shared
    )

  return NewNode(
    node.key, node.value,
    node.left,   // shared
    put(node.right, key, value)
  )
```

This is **path copying**. There is no `node.left = ...` assignment, because every node is immutable.

### 6.2. Height `h` Determines Cost

For a tree of height `h`:

\[
T_{\text{get}}=O(h),\qquad
T_{\text{put}}=O(h),\qquad
\text{new nodes}=O(h)
\]

If the tree is balanced, `h=O(log n)`. If the BST is **not self-balancing**, inserting sorted keys can skew the tree into a long chain:

```text
1
 \
  2
   \
    3
     \
      4
```

Then `h=O(n)`. A "persistent BST" is not automatically a good production persistent map.

### 6.3. Deletion Needs More Care Than Insertion

Deleting a leaf node can rebuild a simple path. Deleting a node with two children requires picking a predecessor/successor or merging two subtrees, then constructing the new path according to BST rules. If the tree must stay balanced, deletion may also require rotations/rebalancing.

You cannot simply "drop an old link" on a node shared with an earlier version; appropriate replacement nodes must be built.

## 7. Persistent Balanced Trees: AVL and Red–Black Trees

Because a skewed BST can degrade to O(n), many persistent Map/Set structures rely on **self-balancing search trees**.

### 7.1. AVL Trees

AVL maintains the height difference of two subtrees within bounds. When insertion or deletion causes imbalance, the algorithm performs single or double rotations as needed.

In the immutable variant:

- Rotations **never mutate old nodes**.
- A small number of new nodes are constructed to describe the post-rotation tree.
- Unrelated branches remain shared.
- Updates traverse a path of height O(log n).

### 7.2. Red–Black Trees

Red–black trees use node colors and invariants to keep height O(log n). A persistent implementation likewise constructs new nodes when recoloring or rotating, without mutating nodes referenced by old versions.

### 7.3. A Key Distinction to Remember

**Path copying** is the mechanism for keeping versions; **balancing** is the mechanism for bounding height. They are two distinct responsibilities:

| Responsibility | Question |
| --- | --- |
| Persistence | Do old copies remain valid when a new version is updated? |
| Balancing | Can worst-case height skew toward n? |
| Comparator | Under what consistent rule are keys ordered? |
| API semantics | How are iteration order, nulls, equality, and errors handled? |

A tree can be persistent without balancing; balanced without persistence (mutable); or both persistent and balanced.

## 8. Persistent Vectors: Random Access via Wide-Branching Tries

A singly linked list fits `head/tail/prepend`, but is awkward for index-based access. **Persistent vectors** typically use wide-branching trees, such as a **bit-partitioned vector trie**.

Instead of a binary tree with at most 2 children per node, each node can hold up to **32 branches**. The index is split into bit chunks to route from root to leaf.

### 8.1. Intuition Behind 5-Bit Grouping

Since \(32 = 2^5\), each level can consume 5 bits of the index:

```text
index bits:
[high chunk] [middle chunk] [low chunk]
     ↓             ↓             ↓
    root         child        leaf slot
```

Illustration:

```text
             Root
       /      |      \
    Node0   Node1   Node2
    /...     /...     /...
  values   values   values
```

Because the branching factor is large, even with a huge element count, the number of levels stays small. However, **tail layout, empty slots, rebalancing, and index semantics** vary across libraries; not all persistent vectors are identical.

### 8.2. Updating an Index

```text
v0: root → A → B → [value i]
v1: root'→ A'→ B'→ [new value i]
```

Only nodes along the index path and the modified leaf are created; other children are reused.

With branching factor \(B\):

\[
T_{\text{get}} \approx O(\log_B n)
\]

\[
T_{\text{set}} \approx O(\log_B n)
\]

Each update allocates several new nodes along the path and may copy small slot arrays inside nodes. Those details affect **allocation** and cache behavior.

### 8.3. Append Is Not Always O(1) in Every Case

Many vector trie implementations keep a **tail buffer** to make appending fast in the common case. When the tail fills up, it must be flushed into the tree; sometimes the root must grow taller. Exact complexity depends on the implementation and whether amortized or worst-case bounds are stated.

Avoid claiming "every persistent vector append is O(1)" or "every append copies n elements". Read the contract of the specific structure.

### 8.4. When to Use a Persistent Vector

When you need:

- Frequent index-based reads/updates.
- Multiple coexisting versions.
- Undo/redo with snapshots of an entire sequence.
- Mapping or splicing by index without mutating old copies.
- Avoiding full-array copying on each small update.

If you only stream once and discard the data, a plain array or `ArrayList` can be simpler and faster.

## 9. Persistent Hash Maps and HAMTs

A persistent map needs fast key lookup/updates without copying an entire `HashMap` on every change. **Hash Array Mapped Trie (HAMT)** is a common design for immutable hash maps.

### 9.1. Routing by Chunks of the Hash

Instead of ordering keys via comparisons like a BST:

1. Compute the key's hash.
2. Use one bit chunk to select the branch at the current level.
3. Use the next bit chunk for the next level.
4. Reach a leaf or collision node to inspect the key.
5. On insert/update, build new nodes along the path to the key; share all other branches.

With 5 bits per level, there are up to 32 choices at each level.

```text
hash(k) = [bit chunk 0][bit chunk 1][bit chunk 2]...

        root
         ↓ chunk 0
       branch
         ↓ chunk 1
       branch
         ↓
    leaf/collision
```

### 9.2. Compressed Child Slots via Bitmaps

Allocating all 32 child slots when a node has only 2 occupied paths would waste space. Some HAMTs use a **bitmap** to mark which slots actually have children, and store a compact child array.

The number of slots before bit `k` is computed from the count of set bits preceding it (*popcount*) in the bitmap, mapping a logical slot to a compressed array index.

This is an **implementation detail**, not a mandatory condition for every hash trie.

### 9.3. Collisions Do Not Vanish

Two keys can share a full hash or match on hash prefixes across multiple levels. A HAMT needs a mechanism such as a collision node to distinguish keys by equality. Performance still depends on **hash distribution** and collision handling.

You cannot claim every HAMT operation is worst-case O(1) independent of key count. With well-distributed hashes and a sound implementation, paths are usually short; adverse collisions can increase time and memory costs.

### 9.4. Comparison with Balanced Trees

| Property | Persistent Balanced Tree | Persistent Hash Trie / HAMT |
| --- | --- | --- |
| Routing | Key comparison | Bits of the hash |
| Sorted iteration | Natural via comparator | Usually does not guarantee sorted order |
| Lookup / update | O(log n) worst-case if properly balanced | Typically short paths with good hashes; collision-dependent |
| Update cost | Copy path + rebalance if needed | Copy path + update bitmap/collision |
| Key requirement | Consistent comparator | Stable hash/equality |
| Iteration contract | Can be sorted | Library-dependent |

Choose the structure by **query pattern and iteration contract**, not by the number of letters in "HAMT".

## 10. How Does Structural Sharing Differ from Shallow Copy?

Both can hold references to old objects, yet **their guarantee models differ**.

### 10.1. Shallow Copy of an Object Collection

```java
record Item(String sku, List<String> tags) {}

List<Item> original = new ArrayList<>();
original.add(new Item("BOOK", new ArrayList<>(List.of("edu"))));

List<Item> copied = new ArrayList<>(original);

// "copied" is a different list, yet Item and tags are shared.
copied.get(0).tags().add("sale");

// original.get(0).tags() now also sees "sale".
```

This is **sharing mutable elements**, not safe immutability.

### 10.2. Structural Sharing in Persistent Structures

Intentional sharing is safe only when:

- Shared nodes never mutate.
- Nested keys/values uphold immutable semantics or are appropriately snapshotted.
- No references to internal mutable arrays are exposed for callers to mutate.
- No callbacks mutate nodes during traversal.

Under those conditions, sharing is a **value-preserving optimization**.

### 10.3. Java's `List.copyOf` Is Not a Persistent Vector Library

```java
List<String> snapshot = List.copyOf(mutableList);
```

It gives an unmodifiable list via its API; it does not provide `snapshot.setPersistent(index, value)` backed by a path-copied trie. The implementation may reuse certain already-unmodifiable sources under its contract; do not infer **how it shares memory**.

### 10.4. `Collections.unmodifiableList` Is a View

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");

// view now sees "B" as well.
```

The view blocks mutation **through the view**, yet elements can still change if `source` changes. Hence a view is neither an independent snapshot nor a persistent version.

## 11. Deep Immutability and Key/Value Contracts

A persistent map can be immutable in **its internal nodes** and still be unsafe if values are mutable objects.

```java
Map<String, List<String>> mutableValues = new HashMap<>();
mutableValues.put("roles", new ArrayList<>(List.of("viewer")));
```

If a `List<String>` value is stored in an immutable tree while an external mutable alias remains, a caller can edit the role list **without creating a new version**. Logical snapshots would then change "across time".

### 11.1. Rules When Placing Values in a Persistent Map

- Use immutable value objects, such as `record UserRole(String name)` with immutable components.
- Or perform defensive copying at the proper layer before inserting.
- Or clearly document that callers must not mutate keys/values and enforce checks at boundaries.
- Never allow iterators or accessors to expose internal mutable nodes or arrays.

### 11.2. Keys Must Also Be Stable

If a key changes its `compareTo`, `hashCode`, or `equals` outcome **after insertion**, lookups may fail to find the key or ordering/hash invariants may break.

In the Java sample, `Integer` keys are immutable and have a stable `Comparable`. With custom domain keys, ensure an appropriate comparator/equality contract.

### 11.3. "`final`" Differs from "Deeply Immutable"

`final List<T> items` forbids reassigning the `items` reference; **it does not forbid `items.add(...)`**. A `record` automatically stores components in `final` fields, yet it does not deep-copy nested collections either. Safe persistence requires **every observable path of the data** to honor the contract.

## 12. Versions, Values, and Reference Identity

Two versions can **share parts of memory**, while each root represents a distinct state value.

```text
v0 = {a: 1, b: 2}
v1 = v0.put(a, 10)

value(v0) = {a: 1, b: 2}
value(v1) = {a: 10, b: 2}
```

The branch holding `b` may share the **exact same reference identity** in both versions. That identical reference is an implementation detail; the primary API should present a **value contract**.

### 12.1. When a Value Does Not Change

```text
v2 = v0.put(a, 1)  // a is already 1
```

An implementation may return **the old root itself** to avoid allocation. However, this is an implementation-specific optimization; do not assume every persistent library returns identical objects.

### 12.2. Equality Must Be Defined Explicitly

- `==` on Java references checks **the same object**.
- `equals` can measure **contents** if the class implements it.
- On a simple custom map that has not overridden `equals`, do not call `map1.equals(map2)` to assert that two maps hold the same key–value pairs.
- Verify contents via `get`/entries or contract-defined equality APIs.

### 12.3. Referential Transparency at the Value-Model Level

In FP, we typically reason that an update returns a **well-defined value** without side effects on the old version. Yet object allocations are observable in Java via object identity, memory profilers, and GC. Do not conflate **semantic equivalence** with **identical physical reference**.

## 13. Time and Memory Costs: Summary Table

Notation:

- `n`: number of elements.
- `h`: tree height.
- `B`: trie branching factor.
- `k`: index / prefix length in a linked list.
- "New nodes" counts nodes allocated to preserve the old version, excluding wrapper/helper objects.

| Structure | Lookup | Update Preserving Old Version | Approx. New Nodes | Notes |
| --- | --- | --- | --- | --- |
| Persistent singly list | Index k: O(k) | Prepend O(1), replace k O(k), append O(n) | 1 or O(k)/O(n) | Shares tail |
| Persistent unbalanced BST | O(h) | O(h) | O(h) | `h` can equal n |
| Persistent AVL/RB tree | O(log n) | O(log n) | O(log n) | Includes balancing work |
| Persistent vector trie | O(log_B n) | Set O(log_B n) | Proportional to trie depth | Tail/append varies by library |
| Persistent HAMT | Depends on hash depth/collisions | Copies hash path | Along update path | Not sorted by default |
| Copy full `ArrayList` | Index O(1) | Copy before update O(n) | O(n) slot refs | Usually good locality |
| Mutable array without history | Index O(1) | Set O(1) | 0 when capacity suffices | Not persistent |

### 13.1. A Hypothetical Model Comparison

With a balanced tree of `n ≈ 1,000,000`, ideal binary height is on the order of a few dozen levels. Updating one leaf can create roughly `O(log₂ n)` nodes instead of copying one million entries.

However, actual node counts also depend on **metadata, balancing, node arity, compression, and equal-value policies**. This is a complexity argument, **not a JVM benchmark result**.

### 13.2. Cost of a Single Node

A Java node carries an object header, reference fields, alignment padding, and allocation/GC costs. You cannot take "20 nodes" and conclude "only 20×8 bytes" because object layout, compressed oops, and JVM details apply.

### 13.3. Estimating Snapshot Memory Requires Total Cost Analysis

If retaining `m` versions of a structure with `n` elements:

- Full copy: may need around O(mn) entry references.
- Path-copy on a balanced tree with one update per version: newly allocated nodes may be roughly O(n + m log n).
- However, versions may contain **large differing branches** or hold large value objects, so real total memory depends on update patterns and which versions are retained.

Do not treat the second formula as a space guarantee from any library.

## 14. What Structural Sharing Does Not Solve

Persistent data structures are a design tool, not a free optimization.

### 14.1. Allocation and Garbage Collection

Every update can allocate a new path. At millions of updates per second, allocation rate and GC can become bottlenecks. A new version is lighter than a full copy, yet **does not mean zero allocation**.

### 14.2. Cache Locality

Contiguous arrays in memory typically have strong cache locality. Linked nodes or multi-pointer tries can increase pointer chasing and cache misses. An O(log n) algorithm can lose to a small O(n) array copy due to constant factors.

### 14.3. Retention of Old Versions

If an undo list retains 10,000 roots, every node still reachable from those roots stays alive on the heap—even nodes "deleted" from newer versions.

GC reclaims nodes only when **no root retains them**. Thus you need policies to:

- Bound the number of snapshots.
- Compact or squash history where appropriate.
- Evict history according to a retention policy.
- Ensure caches do not hold old roots unboundedly.
- Measure heap usage and GC under realistic workloads.

### 14.4. Does Not Solve Serialization Automatically

Saving a DAG with shared nodes into plain JSON can produce duplicate copies on serialization or lose reference sharing on deserialization. Preserving sharing across storage requires graph-aware formats or explicit content-addressed/ID sharing.

### 14.5. Does Not Guarantee Atomic Transactions

An immutable root can be published atomically via one reference, yet **multiple databases, payments, emails, or objects outside that root** still need appropriate transactions and coordination.

## 15. Practical Usage Patterns

### 15.1. Undo / Redo in Editors

```text
history = [state0, state1, state2]
current = state2

Undo → current = state1
Redo → current = state2
```

No need to invert each edit if appropriate snapshots are retained. Large histories still need retention and storage strategies; graphics applications may also use command logs or deltas when payloads are huge.

### 15.2. Time-Travel Debugging

After each pure state transition:

```text
s0 --Action A--> s1 --Action B--> s2
```

We can retain roots `s0, s1, s2` to replay states and pinpoint the first diverging step.

Requirement: all shared data must truly be stable, and external side effects such as sending mail or writing to a DB **must not automatically re-fire** merely from replaying state transitions.

### 15.3. Branch/Fork and Speculative Computation

```text
          s0
         /  \
       s1a  s1b
       /      \
     s2a      s2b
```

Two branches can share most of their structure from `s0`. Selecting a winning branch requires no mutation to the original. However, "merging two branches" is **a separate domain problem**, not automatically trivial just because structural sharing exists.

### 15.4. Reducers and State Applications

A pure reducer:

```java
AppState next = reduce(previous, action);
```

can return a new root changing only part of the state. This makes state transitions straightforward to unit test. If a UI framework relies on reference identity to detect changes, understand the framework's contract; a no-op update may return the same instance, though you should not rely on that unless guaranteed by the API.

### 15.5. Snapshots for Multiple Readers

If multiple threads read **a safely published immutable root**, no locks are needed to protect immutable nodes. A writer can build a new root and publish it. Mutable value objects inside would break this assumption, and multiple writers still need coordination.

## 16. Concurrency: Immutable Snapshots and `AtomicReference`/CAS

For a single state holding a persistent map, the root can be published via `AtomicReference`:

```java
AtomicReference<PersistentBstMap<Integer, String>> ref =
    new AtomicReference<>(initialMap);
```

A pure update:

```java
ref.updateAndGet(oldState ->
    oldState.put(42, "updated")
);
```

`oldState` is untouched. A reader holding a reference to `oldState` can continue viewing its snapshot, while new readers see the newly published root.

### 16.1. Why Must the Callback Be Pure?

`AtomicReference.updateAndGet` may invoke the update function **multiple times** if CAS fails under contention. If the callback is:

```java
oldState -> {
    sendEmail(); // Wrong: can repeat.
    return oldState.put(42, "updated");
}
```

the email could be sent multiple times even though only one root is published. Never perform I/O or global updates inside a function used as a retry transformation.

### 16.2. Atomic Publication Differs from a Transaction

CAS on **a single reference** provides atomicity for updating that root. It does not automatically guarantee:

- Updating two separate references atomically as one transaction.
- Updating multiple database records.
- Sending notifications exactly once.
- Resolving business rules when two users concurrently edit **the same key**.
- Ensuring callers read roots consistent with external data without an explicit protocol.

Multi-source invariants require designing transactions, versioning, or idempotency in the shell.

### 16.3. Safe Publication

`AtomicReference` provides the memory-synchronization semantics needed to publish a root safely in Java. Nodes with `final` fields keep structural state stable, yet **cannot rescue mutable values** or objects leaked during construction.

### 16.4. When Conflicts Carry Business Meaning

Two independent updates can be retried by CAS onto the latest root, yet when an input means "update only if version is still X", unconditional retry violates the contract. Check the version inside the state transition or reject conflicts as designed.

## 17. Functional Transformations: `map`, `fold`, Composition, and Sharing

Functional programming frequently transforms whole collections with `map`, `filter`, `fold`, or `flatMap`. Not every operation leverages the same amount of structural sharing.

### 17.1. Changing One Path vs. Mapping Everything

```text
state.withUser(42, userUpdated)
```

changes one path in a Map tree and may copy O(log n) nodes.

```text
users.map(user -> transform(user))
```

if it alters **every element**, it may have to allocate most or all of a new structure. Some libraries keep unchanged branches intact, yet that is a specific optimization, not implied by the name `map`.

### 17.2. `fold` Can Use an Immutable Accumulator

```text
foldLeft(initial, items, update)
```

If each `update` creates a persistent version, we can keep or discard intermediate versions. When intermediate history is not needed, a local builder can reduce allocations. When step-by-step debugging is valuable, version history clearly earns its cost.

### 17.3. The Functor Law Holds by Value

The composition law of `map` is often stated as:

\[
map(g, map(f, xs)) \equiv map(g\circ f, xs)
\]

The symbol `≡` here means **value equivalence per contract**, not identical reference identity or allocation count. If callbacks have side effects, observable results can differ, especially under lazy or parallel evaluation.

### 17.4. Monads Do Not Reduce Allocations Automatically

`flatMap` composes computations in contexts like `Optional`/`Result`/`List`, without guaranteeing optimal persistent storage. Separate **algebraic abstractions for composition** from **physical data representation**.

### 17.5. Lazy Evaluation Also Differs from Persistence

A lazy sequence defers computing elements until needed. A persistent collection preserves multiple accessible versions. Some structures are both lazy and persistent, yet **the two properties are independent**. Lazy structures may also hold memoized caches with internal state requiring synchronization under multithreading.

## 18. Choose Representation by Workload, Not the Label "Immutable"

Identify which operations matter most.

| Workload | Option Worth Considering | Needs Further Checking |
| --- | --- | --- |
| Frequent prepend and tail | Persistent singly linked list | Slow random access |
| Frequent keyed updates needing sorted iteration | Persistent balanced tree | Comparator and rebalancing cost |
| Frequent keyed Map updates without sorting | Persistent HAMT | Hash quality/collisions, iteration contract |
| Frequent index-based reads/updates | Persistent vector trie | Tail, concat, slicing, memory locality |
| Build once, read afterward | Mutable builder → immutable snapshot | Ownership and defensive copy |
| Mostly in-place writes, no history kept | Mutable array/map with clear owner | Concurrency, rollback, and aliasing |
| Multi-step undo/redo | Persistent versions or command log | Retention/GC and redo semantics |
| Many readers, few writers | Immutable root + atomic publication | Snapshot freshness, value deep immutability |
| Needs persistence across restarts | Database/log/serialization | Durability does not come from structural sharing |

### 18.1. Use Libraries When Appropriate

A production persistent vector or HAMT demands careful handling of subtle cases: collisions, balancing, iteration, hash consistency, null policies, memory layout, concurrent usage, and performance. **Do not build a general-purpose library yourself merely because a BST demo works.**

Evaluate libraries on:

- API contract and documented complexity.
- Key equality/hash/comparator semantics.
- Handling of nulls and element mutability.
- Serialization and interop with Java collections.
- Maturity, test coverage, maintenance, and upgrade path.
- Benchmarks on your project's actual workload.

### 18.2. Do Not Force Complex Structures on a Team Too Early

If `N=30` with a few updates per day, a fresh `List.copyOf` can be plenty clear. With `N=1,000,000` and thousands of snapshots, structural sharing may pay off. That is a **hypothesis to measure**, not a fixed cutoff.

## 19. Complete Java 17+ Program: Persistent List and BST

This demo provides two structures:

1. `PList<T>` — a linked list with `prepend`, `tail`, `get`, and `replaceAt`. Every "modifying" operation returns a new object; path copying shares the suffix.
2. `PMap<K,V>` — an **unbalanced persistent BST** with `put`, `get`, `keysInOrder`, and `size`. Updating a key reuses unchanged branches.

The goal is observing **real reference sharing**, not optimizing performance. With sorted key insertions, the BST can skew to O(n), and deep recursion can cause `StackOverflowError`. Do not use this implementation to replace a production persistent Map.

Save the code to `PersistentStructureSharingDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

public class PersistentStructureSharingDemo {

    // An immutable node holding only value and a next reference.
    static final class Link<T> {
        final T value;
        final Link<T> next;

        Link(T value, Link<T> next) {
            this.value = Objects.requireNonNull(value);
            this.next = next;
        }
    }

    static final class PList<T> {
        private final Link<T> head;
        private final int size;

        private PList(Link<T> head, int size) {
            this.head = head;
            this.size = size;
        }

        static <T> PList<T> empty() {
            return new PList<>(null, 0);
        }

        int size() {
            return size;
        }

        boolean isEmpty() {
            return size == 0;
        }

        PList<T> prepend(T value) {
            return new PList<>(
                new Link<>(value, head),
                Math.addExact(size, 1)
            );
        }

        PList<T> tail() {
            if (isEmpty()) {
                throw new NoSuchElementException(
                    "Empty list has no tail"
                );
            }

            // Only change the root; nodes after head are shared.
            return new PList<>(head.next, size - 1);
        }

        T get(int index) {
            Objects.checkIndex(index, size);

            Link<T> current = head;

            for (int i = 0; i < index; i++) {
                current = current.next;
            }

            return current.value;
        }

        PList<T> replaceAt(int index, T value) {
            Objects.checkIndex(index, size);
            Objects.requireNonNull(value);

            Link<T> nextHead = replace(head, index, value);

            return nextHead == head
                ? this
                : new PList<>(nextHead, size);
        }

        // Copy the prefix; reuse the unchanged suffix.
        private static <T> Link<T> replace(
            Link<T> current,
            int index,
            T value
        ) {
            if (index == 0) {
                return Objects.equals(current.value, value)
                    ? current
                    : new Link<>(value, current.next);
            }

            Link<T> next =
                replace(current.next, index - 1, value);

            return next == current.next
                ? current
                : new Link<>(current.value, next);
        }

        List<T> toList() {
            List<T> values = new ArrayList<>(size);
            Link<T> current = head;

            while (current != null) {
                values.add(current.value);
                current = current.next;
            }

            return List.copyOf(values);
        }
    }

    // Immutable tree. count stores the subtree size.
    static final class BNode<K, V> {
        final K key;
        final V value;
        final BNode<K, V> left;
        final BNode<K, V> right;
        final int count;

        BNode(
            K key,
            V value,
            BNode<K, V> left,
            BNode<K, V> right
        ) {
            this.key = Objects.requireNonNull(key);
            this.value = Objects.requireNonNull(value);
            this.left = left;
            this.right = right;
            this.count = Math.addExact(
                1,
                Math.addExact(
                    left == null ? 0 : left.count,
                    right == null ? 0 : right.count
                )
            );
        }
    }

    static final class PMap<
        K extends Comparable<? super K>, V
    > {
        private final BNode<K, V> root;

        private PMap(BNode<K, V> root) {
            this.root = root;
        }

        static <K extends Comparable<? super K>, V>
        PMap<K, V> empty() {
            return new PMap<>(null);
        }

        int size() {
            return root == null ? 0 : root.count;
        }

        Optional<V> get(K key) {
            Objects.requireNonNull(key);

            BNode<K, V> current = root;

            while (current != null) {
                int comparison = key.compareTo(current.key);

                if (comparison == 0) {
                    return Optional.of(current.value);
                }

                current = comparison < 0
                    ? current.left
                    : current.right;
            }

            return Optional.empty();
        }

        PMap<K, V> put(K key, V value) {
            Objects.requireNonNull(key);
            Objects.requireNonNull(value);

            BNode<K, V> nextRoot =
                insert(root, key, value);

            // If value is unchanged per equals:
            // no need to allocate a new wrapper version.
            return nextRoot == root
                ? this
                : new PMap<>(nextRoot);
        }

        private BNode<K, V> insert(
            BNode<K, V> current,
            K key,
            V value
        ) {
            if (current == null) {
                return new BNode<>(
                    key, value, null, null
                );
            }

            int comparison =
                key.compareTo(current.key);

            if (comparison == 0) {
                return Objects.equals(current.value, value)
                    ? current
                    : new BNode<>(
                        current.key,
                        value,
                        current.left,
                        current.right
                    );
            }

            if (comparison < 0) {
                BNode<K, V> nextLeft =
                    insert(current.left, key, value);

                return nextLeft == current.left
                    ? current
                    : new BNode<>(
                        current.key,
                        current.value,
                        nextLeft,
                        current.right
                    );
            }

            BNode<K, V> nextRight =
                insert(current.right, key, value);

            return nextRight == current.right
                ? current
                : new BNode<>(
                    current.key,
                    current.value,
                    current.left,
                    nextRight
                );
        }

        List<K> keysInOrder() {
            List<K> keys = new ArrayList<>(size());
            collect(root, keys);
            return List.copyOf(keys);
        }

        private void collect(
            BNode<K, V> current,
            List<K> out
        ) {
            if (current == null) {
                return;
            }

            collect(current.left, out);
            out.add(current.key);
            collect(current.right, out);
        }
    }

    static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // A) Persistent list: create versions with cons.
        PList<String> empty = PList.empty();

        PList<String> list0 = empty
            .prepend("C")
            .prepend("B")
            .prepend("A");

        PList<String> list1 = list0.prepend("X");
        PList<String> list2 = list0.replaceAt(1, "b");

        check(
            list0.toList().equals(List.of("A", "B", "C")),
            "list0 was modified"
        );

        check(
            list1.toList().equals(List.of("X", "A", "B", "C")),
            "prepend failed"
        );

        check(
            list2.toList().equals(List.of("A", "b", "C")),
            "replaceAt failed"
        );

        check(
            list0.tail().toList().equals(List.of("B", "C")),
            "tail failed"
        );

        // Reference identity is only used for implementation testing.
        check(
            list1.head.next == list0.head,
            "prepend did not share the full suffix"
        );

        check(
            list2.head.next.next == list0.head.next.next,
            "replaceAt did not share suffix C"
        );

        PList<String> sameList = list0.replaceAt(1, "B");

        check(
            sameList == list0,
            "No-op update should keep the exact same root"
        );

        // B) Persistent BST: insert a few keys to observe path-copy.
        PMap<Integer, String> map0 = PMap.empty();

        PMap<Integer, String> map1 = map0
            .put(10, "ten")
            .put(5, "five")
            .put(15, "fifteen")
            .put(3, "three");

        PMap<Integer, String> map2 =
            map1.put(5, "FIVE");

        check(map0.size() == 0, "map0 is not empty");
        check(map1.size() == 4, "map1 wrong size");
        check(map2.size() == 4, "update wrong size");

        check(
            map1.get(5).orElseThrow().equals("five"),
            "Mutated old value"
        );

        check(
            map2.get(5).orElseThrow().equals("FIVE"),
            "Did not replace value in new map"
        );

        check(
            map1.keysInOrder().equals(List.of(3, 5, 10, 15)),
            "Wrong BST key order"
        );

        check(
            map1.root.right == map2.root.right,
            "Right subtree should be shared"
        );

        check(
            map1.root.left.left == map2.root.left.left,
            "Node key=3 should be shared"
        );

        PMap<Integer, String> sameMap =
            map1.put(5, "five");

        check(
            sameMap == map1,
            "No-op put must return the old root in demo"
        );

        // C) Two independent history branches from the same map1.
        PMap<Integer, String> branchA =
            map1.put(7, "seven");

        PMap<Integer, String> branchB =
            map1.put(12, "twelve");

        check(
            branchA.get(7).isPresent(),
            "Branch A missing key 7"
        );

        check(
            branchA.get(12).isEmpty(),
            "Branch A leaked change from B"
        );

        check(
            branchB.get(12).isPresent(),
            "Branch B missing key 12"
        );

        check(
            branchB.get(7).isEmpty(),
            "Branch B leaked change from A"
        );

        check(
            map1.get(7).isEmpty()
                && map1.get(12).isEmpty(),
            "Old root was modified"
        );

        // D) Publish new root via AtomicReference.
        AtomicReference<PMap<Integer, String>> current =
            new AtomicReference<>(map1);

        PMap<Integer, String> published =
            current.updateAndGet(
                oldMap -> oldMap.put(20, "twenty")
            );

        check(
            published.get(20).orElseThrow().equals("twenty"),
            "New root missing key 20"
        );

        check(
            map1.get(20).isEmpty(),
            "Old root modified after atomic update"
        );

        System.out.println(
            "PASS: persistence, sharing, versions and CAS"
        );

        System.out.println("v0 list: " + list0.toList());
        System.out.println("v1 list: " + list1.toList());
        System.out.println("v2 list: " + list2.toList());

        System.out.println(
            "map1 keys: " + map1.keysInOrder()
        );
    }
}
```

### 19.1. How to Run

In the directory containing the Java file:

```bash
javac PersistentStructureSharingDemo.java
java PersistentStructureSharingDemo
```

Expected output:

```text
PASS: persistence, sharing, versions and CAS
v0 list: [A, B, C]
v1 list: [X, A, B, C]
v2 list: [A, b, C]
map1 keys: [3, 5, 10, 15]
```

### 19.2. What the Program Proves

- `list0` keeps its value after `list1` and `list2` are created.
- `prepend` shares the old head directly as the suffix of the new version.
- `replaceAt(1)` copies the prefix up to index 1 while keeping node `C`.
- `map2.put(5,"FIVE")` replaces the value in the new map; the old map keeps `"five"`.
- The BST reuses the `right` subtree and the unaffected `key=3` branch.
- Two branches growing from `map1` do not leak changes into each other.
- `AtomicReference.updateAndGet` publishes a new root without mutating `map1`.
- No-op updates are optimized in **this demo implementation** to return the old root.

### 19.3. What the Program Does Not Prove

- An unbalanced BST can degrade to O(n) and risk stack overflow when deep.
- `PList.replaceAt` uses recursion and is unsuitable for extremely deep lists.
- `PMap` does not implement deletion, full iterators, `equals`/`hashCode`, serialization, customizable null-value policy, or balanced rotations.
- It only contains illustrative checks, not real multi-threaded load tests.
- Generic `V` is not proven deeply immutable by Java; callers must honor the contract.
- `AtomicReference` does not provide transactions across multiple I/O sources.
- There is no benchmark; do not call this demo "faster than `HashMap`" from a single run.

## 20. Testing Correctness, Sharing, and Version Independence

A persistent structure should be verified at **two layers**:

**Layer 1 — Value behavior (mandatory for every implementation):**

- `get`/`size`/iteration return expected values.
- Updates return a correct new version.
- Old versions retain their data.
- Two branches from the same root do not interfere with each other.
- Index/key/null errors match the contract.
- Consistency across repeated updates.

**Layer 2 — Sharing and performance promises (when guaranteed by the implementation's contract):**

- Unchanged branches retain reference identity.
- Newly allocated node counts fall within expected bounds.
- No-op updates do not allocate if promised.
- Depth stays bounded if the tree is balanced.
- GC/retention stays within budget.

Business code should not depend directly on `root.right == old.root.right`; that is an **internal implementation test**. Another library can preserve exact value semantics with a different sharing strategy.

### 20.1. Property Preservation

For `v1 = v0.put(k,x)`:

```text
v0.get(k) == old value
v1.get(k) == x
v0.get(j) == v1.get(j)  for j != k
```

Assuming `k, j` are valid keys, the comparator is stable, and value equality is well-defined.

### 20.2. Branch Independence Property

```text
base
  ├── left  = base.put(a, 1)
  └── right = base.put(b, 2)

base does not change
left does not gain changes meant only for right
right does not gain changes meant only for left
```

Note: if `a == b`, expected behavior must be defined differently. The property above applies cleanly when choosing `a != b`.

### 20.3. Differential Testing Against a Reference Map

You can build an oracle model using a `HashMap` **copied separately at every version**:

```java
Map<Integer, String> expected =
    new HashMap<>(previousExpected);

expected.put(key, value);
```

Compare the persistent map's contents against `expected` after every operation. Do not reuse a single mutating `HashMap` as the "old version", or it will lose prior snapshots.

### 20.4. Seeded Property-Based Testing

Generate random `put` sequences with `Random(2026L)`, retain several old roots, and verify:

- Every root against its corresponding oracle Map.
- All `get` lookups for known keys.
- Size and iteration.
- Independent branches.
- No-op and repeated puts.
- Sorted insertion cases to detect **BST degeneration**.

On failure, record the seed, step number, and smallest reproducible operation sequence. For the unbalanced BST in the demo, sorted-key tests must bound size to avoid stack overflow during exploration.

### 20.5. Test Element Mutability Separately

If `V` is a mutable `List<String>`, both roots sharing the same value object can observe mutations. This test exposes **value-contract violations**, not necessarily a bug in path-copied nodes.

## 21. Benchmarking: When Is Sharing Actually Cheaper Than Full Copying?

Do not infer absolute performance from complexity alone. Compare **two strategies that both preserve old versions**:

1. Path-copy `PMap.put` returning a new map.
2. Copying an entire `HashMap` and updating the copy.

Comparing path-copy against `mutableMap.put` directly **without keeping the previous version** compares two different contracts and fails to answer the persistence question.

### 21.1. Workload Axes to Measure

| Axis | Examples |
| --- | --- |
| Key count | 10, 1,000, 100,000 |
| Insertion order | Random, sorted, nearly sorted |
| Update frequency | Single update, repeated updates |
| History retention | Latest root only, 100 roots, 10,000 roots |
| Value type | Primitive wrappers, large value objects |
| Operations | `get`, new `put`, overwrite existing value, delete if supported |
| Environment | JDK, CPU, heap, GC, quota |
| Metrics | ns/op, allocation B/op, GC, retained heap |

An unbalanced BST will **suffer heavily** on sorted inputs; that reveals important facts about its representation, not evidence against persistent balanced trees or HAMTs.

### 21.2. Illustrative JMH Benchmark for Creating New Versions

The class below is a **separate benchmark** requiring JMH dependencies and placed alongside the demo from section 19 in the same package. It assumes the class name `PersistentStructureSharingDemo` remains unchanged.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class PersistentSharingBenchmark {

    @Param({"10", "1000", "10000"})
    public int size;

    private PersistentStructureSharingDemo.PMap<
        Integer, Integer
    > persistent;

    private Map<Integer, Integer> fullCopySource;

    @Setup(Level.Trial)
    public void setup() {
        List<Integer> keys = new ArrayList<>(size);

        for (int i = 0; i < size; i++) {
            keys.add(i);
        }

        // Avoid accidentally benchmarking only the skewed BST case
        // from inserting sorted integers. Without balancing,
        // worst-case O(log n) still does not hold.
        Collections.shuffle(keys, new Random(2026L));

        persistent =
            PersistentStructureSharingDemo.PMap.empty();

        fullCopySource = new HashMap<>();

        for (Integer key : keys) {
            persistent = persistent.put(key, key);
            fullCopySource.put(key, key);
        }
    }

    @Benchmark
    public PersistentStructureSharingDemo.PMap<
        Integer, Integer
    > pathCopyUpdate() {
        return persistent.put(size + 1, 123);
    }

    @Benchmark
    public Map<Integer, Integer> fullCopyUpdate() {
        Map<Integer, Integer> next =
            new HashMap<>(fullCopySource);

        next.put(size + 1, 123);
        return next;
    }
}
```

### 21.3. Reading Results Responsibly

- Both benchmarks **return a new version** without mutating the source.
- Input maps are built ahead of time via `@Setup`.
- JMH provides warmups/forks/measurements, though noise should still be checked.
- Verify **equal value results** across both paths in a dedicated test.
- Results on an unbalanced BST **do not represent** production HAMTs or vector tries.
- Evaluating memory retention requires a separate measurement holding many roots; benchmarking a single update is not enough.
- When measuring a chain of updates, avoid accidentally measuring JIT dead-code elimination or uncontrolled benchmark-state mutation.

### 21.4. Unmeasured Results Table

| Key Count | Path Copy, µs/op | Full Copy, µs/op | B/op | Notes |
| ---: | ---: | ---: | ---: | --- |
| 10 | Not measured | Not measured | Not measured | No conclusion |
| 1,000 | Not measured | Not measured | Not measured | No conclusion |
| 10,000 | Not measured | Not measured | Not measured | No conclusion |

Do not fill fake numbers into the table and present them as real benchmark results.

## 22. Builder/Transient Techniques: Mutation Inside, Immutability Outside

Sometimes a batch of updates needs **only one final result**:

```text
load 100,000 records
map / validate / group
publish final immutable snapshot
```

Calling `persistent.put` for each record may allocate many intermediate paths. An alternative strategy is:

1. Create a mutable builder **owned exclusively by the call**.
2. Perform efficient updates inside the builder.
3. Convert it into an immutable/persistent snapshot.
4. **Disallow mutating the builder after the snapshot is published**, per contract.

Some persistent collection libraries provide optimized **transient/ephemeral builders** for this, leveraging ownership to mutate internal nodes temporarily before converting back to persistent form.

### 22.1. Pure Java Example of the Boundary

```java
static Map<String, Integer> buildCounts(
    List<String> words
) {
    Map<String, Integer> counts = new HashMap<>();

    for (String word : words) {
        counts.merge(word, 1, Integer::sum);
    }

    return Map.copyOf(counts);
}
```

Here mutation stays inside the local, unleaked `counts`. `Map.copyOf` produces an unmodifiable snapshot per contract; **this does not magically turn `HashMap` into a persistent HAMT**.

### 22.2. Do Not Confuse Transients with Shared Mutable State

If a builder is stored globally or exposed to callbacks before completion, another task can mutate it. Boundary immutability requires **not leaking the builder**, and elements must obey the ownership contract.

### 22.3. When to Optimize with a Builder

Measure on your workload:

- How many updates occur in one batch?
- Do you need to retain **every** intermediate version?
- What is the dataset size?
- What is the cost of converting the builder to persistent form?
- Allocation/GC/latency?
- Is there any risk a transient object is used after being "frozen"?

If step-by-step undo is required, a builder keeping only the final state may **fail the requirement**. If no history is needed, a builder can be simpler.

## 23. Common Misconceptions

1. **"Persistent data structures always write to a database."** False: persistence here means retaining in-memory versions.
2. **"Immutable and persistent are synonyms."** No: an unmodifiable value does not necessarily offer a structural-sharing update API.
3. **"Every immutable update must deep-copy every object."** False: structural sharing can reuse unchanged branches.
4. **"Structural sharing means safety even when nodes are mutable."** False: mutating a shared node can corrupt multiple versions simultaneously.
5. **"Copying a reference is a deep copy."** False: nested objects can still remain aliased.
6. **"`List.copyOf` is a persistent vector."** No: it has no path-copy update contract.
7. **"`Collections.unmodifiableList` is a permanent snapshot."** False: the source can change and the view sees those changes.
8. **"Java `record`s are always deeply immutable."** False if components are mutable.
9. **"`final` stops a `List` from accepting `add`."** No: `final` only locks the field reference.
10. **"Persistent list append is O(1) like prepend."** False for a simple singly linked list.
11. **"Persistent lists have O(1) index lookup."** No: linked lists must traverse nodes.
12. **"Every persistent tree update is O(log n)."** False if the BST is unbalanced.
13. **"Path copying alone keeps a tree balanced."** False: balancing is a separate responsibility.
14. **"HAMTs have no hash collisions."** False: collisions and equality still have to be handled.
15. **"HAMTs always provide sorted iteration."** No: depends on the structure and contract.
16. **"Vector tries always have O(1) worst-case append."** Do not generalize; it depends on the implementation and tail handling.
17. **"Fewer new nodes strictly mean fewer total bytes."** False: node object/array overhead and JVM layout matter.
18. **"Keeping 100,000 versions costs zero extra memory thanks to sharing."** False: old roots and paths keep nodes alive.
19. **"GC knows which versions are unneeded even when a cache holds roots."** No: while the cache references a root, its nodes stay reachable.
20. **"A persistent Map automatically gives DB transactions."** No: persistence and durability/transactions are orthogonal.
21. **"An immutable root guarantees sending an email exactly once."** No: delivery involves I/O and separate retry semantics.
22. **"`AtomicReference.updateAndGet` runs its callback exactly once."** No: CAS retries can invoke it repeatedly.
23. **"It is safe to log or send email freely inside `updateAndGet`'s callback."** False: side effects can repeat and misbehave.
24. **"All values in a persistent map are naturally immutable."** No: generic `V` and mutable aliases remain risks.
25. **"Map keys can change hash/comparator behavior after insertion."** Very dangerous: lookup and invariants can break.
26. **"A `map` call always shares all nodes of the old collection."** No: if every value changes, most of the structure may be rebuilt.
27. **"The Functor law says both results must be the exact same Java object."** False: the law compares appropriate value equivalence.
28. **"Persistent is always faster than mutable."** False: workload, size, and constants matter.
29. **"A local mutable builder always breaks purity."** Not if it neither mutates external state nor leaks.
30. **"You can ship this BST demo to production because all tests pass."** No: it lacks balancing, deletion, complete iteration contracts, and many safeguards.
31. **"Old versions do not need testing if the new result is right."** False: non-interference is a core contract.
32. **"Benchmarking one update proves good memory retention."** No: you must measure with many versions retained.
33. **"Keeping lots of snapshots makes undo free."** No: memory/GC costs and retention policies still apply.
34. **"Shallow-copying with mutable children still yields valid time-travel snapshots."** False: old state can mutate through aliases.
35. **"An immutable API alone makes the whole system thread-safe."** No: safe publication, mutable values, concurrent writers, and I/O remain concerns.

## 24. Practice Exercises

**Exercise 1 — Terminology.** Distinguish persistent data structure, immutable value, and durable storage with one example for each.

**Exercise 2 — Sharing Diagram.** Given a tree with root A, children B/C, and B having D/E, draw both roots after changing E to E'. Indicate which nodes are new and which are shared.

**Exercise 3 — Prepend.** Given list `A→B→C`, prepend `X` without mutating the old list. How many nodes must be allocated?

**Exercise 4 — Replacing an Element.** Given list `A→B→C→D`, replace index 1 (B) with b. Which nodes are copied? Which part is shared?

**Exercise 5 — Append.** Why does appending to the end of a simple persistent singly linked list cost O(n), unlike O(1) prepend?

**Exercise 6 — Skewed Tree.** Insert keys 1, 2, 3, 4, 5 sequentially into an unbalanced BST. Draw the tree and estimate its height and lookup complexity for 5.

**Exercise 7 — Balanced Trees.** State the two separate roles of path copying and rotations in a persistent AVL/Red–Black tree.

**Exercise 8 — Tries.** A vector trie has branching factor 32: why is its depth smaller than a binary tree for the same `n`? Which nodes must `set` copy?

**Exercise 9 — HAMT.** Describe how hash bits select branches; explain why collisions and hash quality still matter.

**Exercise 10 — `List.copyOf`.** Contrast `List.copyOf(source)` with `Collections.unmodifiableList(source)` when the caller keeps mutating `source`. Does either protect mutable elements?

**Exercise 11 — Records.** Is `record User(List<String> roles)` deeply immutable? Write a compact constructor using `List.copyOf`. What if the elements are mutable objects?

**Exercise 12 — Value vs. Identity.** Two persistent maps have the same entries yet different roots: how can `==` and content-based equality differ?

**Exercise 13 — Path-Copy Cost.** If a balanced tree has height `h=20`, replacing a leaf typically allocates roughly how many nodes? Why should we not say "always exactly 20 nodes" for every implementation?

**Exercise 14 — Memory Retention.** An application keeps all 50,000 roots after every update. List two benefits and three operational risks.

**Exercise 15 — Undo/Redo.** Design a history structure keeping current state, an undo stack, and a redo stack. When a new edit occurs after undo, how should redo be handled?

**Exercise 16 — Concurrency.** Explain why `AtomicReference.updateAndGet(old -> old.put(...))` should use a pure callback. What can go wrong if sending email inside the callback?

**Exercise 17 — Differential Testing.** Use a copied `HashMap` at each version as an oracle for `PMap`. What cases besides `get` on the new version should be checked?

**Exercise 18 — Benchmarking.** Is comparing persistent `put` directly against in-place mutable `HashMap.put` fair when old versions must be kept? Propose a fair comparison.

**Exercise 19 — Deep Immutability.** A persistent map stores `ArrayList<String>` as values. Callers keep an alias and add elements. Explain the problem and two ways to fix it.

**Exercise 20 — Choosing Structures.** Pick a representation for each workload: (a) prepend at head, (b) index-based updates, (c) sorted-key Map, (d) unordered hashed-key Map. Discuss trade-offs.

**Exercise 21 — Builders.** When importing 100,000 rows and needing only one final snapshot, why can a mutable builder make sense? What conditions keep it from breaking purity?

**Exercise 22 — Higher-Order Functions.** Why does calling `map` with a side-effecting callback not become pure simply because the collection is persistent?

**Exercise 23 — Demo Analysis.** In `PersistentStructureSharingDemo`, explain what `list1.head.next == list0.head` and `map1.root.right == map2.root.right` prove, and why business code should not depend on that identity.

**Exercise 24 — Capstone Exercise.** An editor application manages 1 million nodes, performs 10,000 small edits, needs undo, and has many readers and one writer. Propose a versioned root model, sharing mechanism, snapshot publication, retention policy, and test/benchmark matrix. Point out remaining unresolved limits.

### Answer Hints

- **Exercise 1:** Persistent keeps old roots after updates; immutable prohibits modifying published values; durable survives restarts. A persistent collection in heap memory is still lost if the process exits without serialization.
- **Exercise 2:** New root A' and nodes B'/E'; C and D are shared; old A/B/E remain reachable through root v0.
- **Exercise 3:** One new node X pointing to A; do not copy A/B/C.
- **Exercise 4:** Creates A' and b'; shares suffix C→D; version A→B→C→D stays intact.
- **Exercise 5:** Must rebuild the reference path from head to the new tail in O(n), whereas prepend needs only one node with `next=head`.
- **Exercise 6:** Right-skewed chain 1→2→3→4→5, linear height, and O(n) lookup for the last key.
- **Exercise 7:** Path copying preserves old versions; rotations/recoloring maintain balance invariants, reducing worst-case height.
- **Exercise 8:** Each level selects from up to 32 children, so depth scales roughly as base-32 logarithm; `set` copies the leaf and its ancestors along the path while keeping other children.
- **Exercise 9:** The hash is split into bit chunks selecting slots per level; collision nodes/equality must disambiguate keys sharing a full hash or hash prefix.
- **Exercise 10:** `List.copyOf` provides an unmodifiable membership snapshot per contract; an unmodifiable view reflects changes in the source. Neither automatically deep-copies mutable elements.
- **Exercise 11:** `record User(List<String> roles) { User { roles = List.copyOf(roles); } }`; if elements are mutable, copy elements or use immutable value objects.
- **Exercise 12:** `==` can be false because roots differ; content-based equality over the same entry set can be true. Demo `PMap` does not override `equals`.
- **Exercise 13:** New nodes O(h), on the order of tens; balancing metadata, whether the value actually changes, and node layout differ across implementations.
- **Exercise 14:** Undo/time-travel and branching/versioning; risks include retained heap, GC pauses, unbounded caches/histories, and serialization needs.
- **Exercise 15:** Push prior root onto undo; undo moves current to redo and pops prior root; a new edit after undo usually clears the redo branch per editor contract, or records a separate branch if required.
- **Exercise 16:** CAS can retry and invoke the callback multiple times; sending email inside the callback can send duplicates even though one root update commits.
- **Exercise 17:** Check old root invariance, size, missing keys, sorted traversal, overwrites/no-ops, two branches from one root, and update chains.
- **Exercise 18:** Unfair: in-place mutable `put` discards earlier versions. Compare path-copy against full-HashMap copy plus `put`, or design equivalent snapshot semantics.
- **Exercise 19:** Mutable aliases alter the values seen from old roots; use immutable value types / `List.copyOf` at boundaries or deep copy at the right layer without leaking builders.
- **Exercise 20:** (a) linked list; (b) vector trie; (c) balanced ordered tree; (d) HAMT. Weigh complexity, locality, hash/comparator stability, and memory.
- **Exercise 21:** A builder avoids allocating a path on every single insert; keep it scoped to the call, prevent leaks, and freeze into a snapshot before publishing. If every intermediate version is needed, retain explicit history instead.
- **Exercise 22:** `map` invokes the callback; if the callback modifies globals or runs I/O, the whole pipeline has side effects despite an immutable container.
- **Exercise 23:** Both verify physical reuse of unchanged nodes. Identity is a representation detail and should not drive business logic.
- **Exercise 24:** Use a balanced persistent tree/trie root, bounded history, writer building a new root and publishing via an atomic reference for readers, tests for non-interference/concurrency/undo, and benchmarks for latency and heap retention. I/O transactions and payload deep immutability still require separate design.

## Conclusion

**Persistent data structures preserve multiple versions of the same value without forcing a full data copy on every change.** The essential mechanism is **structural sharing**: creating new nodes along the modified path and reusing intact branches. With persistent lists, `prepend` can be O(1); with balanced trees, updates are typically O(log n); with vector tries and HAMTs, wide branching or hash partitioning enables efficient reads and updates according to representation characteristics.

However, **persistence does not equal disk durability, deep immutability, absolute thread safety, or zero memory cost**. Still-referenced old roots keep nodes alive; path copying creates allocations and pointer indirection; mutable values can break snapshots; publishing a new root does not replace transactions or I/O effect management.

In functional programming, persistent structures are a **practical mechanism for pure state transitions, undo/redo, snapshots, and safe data sharing**. Pick structures according to workload, use local builders where fitting, test both **new values and immutability of old versions**, and measure performance/GC under identical snapshot requirements before adopting an implementation in a production system.

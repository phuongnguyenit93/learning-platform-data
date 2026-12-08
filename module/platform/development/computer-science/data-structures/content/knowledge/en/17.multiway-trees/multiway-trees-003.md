# B-tree Definition and Conventions for Order vs. Minimum Degree

A **B-tree** is a multiway search tree designed to store multiple keys in each node. Instead of each node holding just one key and at most two children like a BST, a B-tree node can contain a sorted sequence of keys and multiple pointers to subtrees. This structure gives the tree a **small height**, reducing the number of node reads required when data resides on disk, in memory pages, or in storage blocks.

When learning B-trees, the first difficulty usually lies not in the search algorithm itself, but in the term **order**. Some texts use "order" to mean the maximum number of children; others use it to describe the maximum number of keys, or use **minimum degree**. If you mix formulas from two different conventions, you can derive the wrong minimum key count, valid child count, or node-splitting condition.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while studying invariants, operations, and time/space complexity to select appropriate structures. This lesson defines B-trees, clarifies the two common conventions, and shows how to convert between them.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a B-tree is a **self-balancing multiway search tree**.
2. State the invariants for key counts, child counts, key ordering, and leaf depth.
3. Distinguish the **minimum degree `t`** convention from the **order `m` = max children** convention.
4. Compute minimum/maximum key counts and minimum/maximum child counts under each convention.
5. Recognize the exception applied to the **root** compared to non-root nodes.
6. Explain why B-trees have logarithmic height and reduce page accesses.
7. Understand the relationship between odd order, even order, and node-splitting strategies.
8. Read B-tree definitions in documentation or APIs without confusing "order", "degree", and "minimum degree".

## 2. Why Do We Need Multiway Trees?

In a BST, a node typically contains one key and has at most two children. When a tree stores millions of keys, even if balanced, a search may still traverse many levels. If each node is stored on a **disk page** or **block** with significant read cost, the number of levels matters greatly.

B-trees increase the number of keys and children in each node:

```text
BST:                         B-tree:

          8                  [ 10 | 20 | 30 ]
         / \                 /     |    |    \
        3  12            <10     10..20 20..30  >30
       / \                  subtrees share same leaf depth
      ...
```

A B-tree node can contain many sorted keys and
partition the key domain into many intervals.

If a node holds dozens or hundreds of keys, it can have many children. **Descending one level eliminates a large portion of the search domain**, so height is typically substantially smaller than a BST storing the same number of keys.

B-trees are commonly used in:

- Database indexes and B-tree-family structures.
- File systems and directories needing keyed access.
- External-memory data structures.
- Applications needing low block/page reads with datasets larger than RAM.

## 3. What Is a B-tree?

A **B-tree** is a multiway search tree satisfying a set of invariants:

1. Each node contains a sequence of keys **sorted in ascending order**.
2. A node with `k` keys, if internal, has `k+1` subtrees.
3. Subtrees contain key intervals partitioned by the keys in the node.
4. All leaf nodes lie at the **same depth**.
5. The key count in each node (with the root exception) lies within a minimum and maximum range specified by the B-tree convention.

Example of a node with three keys:

```text
                  [ 20 | 40 | 70 ]
                 /      |     |      \
                C0     C1    C2       C3

C0: key < 20
C1: 20 < key < 40
C2: 40 < key < 70
C3: key > 70
```

If duplicate keys are allowed, the design must specify where equivalent keys are placed or group them into an entry with a list/count. This lesson assumes **distinct keys** to express intervals using strict inequalities.

The name B-tree does not mean "binary tree". The letter B is kept as the historical name of the structure; a node can have more than two children.

## 4. Three Concepts Not to Equate

In B-tree literature, the following three terms may be used differently:

| Term | Meaning in this lesson |
|---|---|
| **Order `m`** | Maximum number of children of a node under the order-max-children convention |
| **Minimum degree `t`** | Minimum degree according to the definition commonly used in CLRS |
| **Fan-out** | Actual or maximum number of branches/children a node can point to; read in context |

Do not assume `m=t`, or `m=2t`, if a text has not stated its convention. Under the specific conventions below, when `m=2t`, the two formula systems align directly.

## 5. Convention A: B-tree by Minimum Degree t

This is a widely used definition in algorithms textbooks. Let **`t` be the minimum degree**, with `t ≥ 2`.

A B-tree of minimum degree `t` satisfies:

| Property | Non-root node | Root |
|---|---:|---:|
| Minimum keys | `t − 1` | `1` if tree is non-empty |
| Maximum keys | `2t − 1` | `2t − 1` |
| Minimum children if internal | `t` | `2` if root is internal |
| Maximum children | `2t` | `2t` |

Exceptions:

- An empty tree may be represented by an empty root or sentinel root depending on implementation.
- If the tree is non-empty, the root has at least one key.
- The root may have fewer keys than `t−1`; this exception keeps small trees valid.
- If the root is an internal node, it has at least two children.

For an internal node with `k` keys, the child count is `k+1`. Thus:

\[
t-1 \le k \le 2t-1
\]

for non-root nodes, and:

\[
t \le \text{children} \le 2t.
\]

### Example t = 2

When `t=2`:

- Non-root nodes have from `1` to `3` keys.
- Non-root internal nodes have from `2` to `4` children.
- The root has from `1` to `3` keys if the tree is non-empty.
- A node has at most `4` children.

This is precisely a **2–3–4 tree** (one view of a B-tree with minimum degree 2): each node can be a 2-node, 3-node, or 4-node, depending on whether it has 2, 3, or 4 children.

```text
t = 2:

1-key node: [ 20 ]             2 children
2-key node: [ 10 | 20 ]        3 children
3-key node: [ 10 | 20 | 30 ]   4 children
```

### Example t = 3

When `t=3`:

- Each non-root node has from `2` to `5` keys.
- A non-root internal node has from `3` to `6` children.
- A non-empty root has from `1` to `5` keys.

A node holds up to five keys, thus dividing the search domain into up to six intervals.

## 6. Convention B: Order m as Maximum Number of Children

Another convention defines **order `m` as the maximum number of children** of a node. Then:

- Maximum keys is `m−1`.
- Non-root internal nodes have at least `ceil(m/2)` children.
- Minimum keys of a non-root node is `ceil(m/2)−1`.
- A non-leaf root has at least two children; a non-empty root has at least one key.

Formula table:

| Property | Non-root node | Root |
|---|---:|---:|
| Minimum children if internal | `ceil(m/2)` | `2` if internal |
| Maximum children | `m` | `m` |
| Minimum keys | `ceil(m/2)−1` | `1` if tree is non-empty |
| Maximum keys | `m−1` | `m−1` |

Child-count limits apply only to **internal nodes**; leaf nodes have no children, yet must still obey the key-count bounds.

### Example order m = 4

If `m=4` is the maximum number of children:

- At most `3` keys per node.
- Non-root internal nodes have at least `2` children, corresponding to at least `1` key.
- Internal root has at least `2` children.

Since `m=4=2t`, we have `t=2`, matching the minimum degree `t=2` definition.

### Example order m = 5

If `m=5` is the maximum number of children:

- At most `4` keys.
- Non-root internal nodes have at least `ceil(5/2)=3` children.
- Minimum key count is `2`.

A valid non-root internal node therefore has `2`, `3`, or `4` keys, corresponding to `3`, `4`, or `5` children.

## 7. Converting Between the Two Conventions

With order `m` defined as **maximum number of children**, if `m` is even:

\[
m=2t \quad\Longleftrightarrow\quad t=\frac{m}{2}.
\]

Then:

- Max keys: `m−1 = 2t−1`.
- Min keys: `ceil(m/2)−1 = t−1`.
- Max children: `m = 2t`.
- Min children: `ceil(m/2) = t`.

Both conventions yield the same bounds.

If `m` is odd, no integer `t` exists such that `m=2t`. In that case, do not force the order `m` formula into minimum degree `t` via arbitrary rounding. Keep each convention's definition intact.

| Order `m` (max children) | Min keys of regular node | Max keys | Min children of internal node | Max children |
|---:|---:|---:|---:|---:|
| 3 | 1 | 2 | 2 | 3 |
| 4 | 1 | 3 | 2 | 4 |
| 5 | 2 | 4 | 3 | 5 |
| 6 | 2 | 5 | 3 | 6 |
| 7 | 3 | 6 | 4 | 7 |
| 8 | 3 | 7 | 4 | 8 |

The table makes it clear: the formula `ceil(m/2)−1` depends on defining `m` as **max children**. If a source calls `m` max keys, the table will differ.

## 8. Why Do Odd Orders Require Care When Splitting?

In a B-tree of minimum degree `t`, a full node has `2t−1` keys. When splitting, we promote the `t`-th median key to the parent, leaving:

- `t−1` keys in the left node.
- `t−1` keys in the right node.

Both new child nodes meet the exact minimum key count.

With an odd max-children order `m`, a full node has at most `m−1` keys. If you split **as soon as it becomes full** before inserting another key, after promoting one median key only `m−2` keys remain to divide between two sides; both sides cannot get at least `ceil(m/2)−1` keys. Therefore, an implementation for odd order often **allows temporary overflow after insertion**, then splits the `m`-key node into two nodes, each having enough keys to meet the minimum.

Example order `m=5`:

```text
Valid full node:
    [ 10 | 20 | 30 | 40 ]     4 keys

After inserting 50, temporary overflow:
    [ 10 | 20 | 30 | 40 | 50 ] 5 keys

Promote median 30:
        [ 30 ]
       /    \
 [10 | 20] [40 | 50]
    2 keys     2 keys

Each child node has at least 2 keys.
```

This is a practical reason why splitting algorithms and order definitions in textbooks can differ. For a B-tree of minimum degree `t`, top-down algorithms usually **split a full child before descending into it**, because a full structure has exactly `2t−1` keys. For some odd-order conventions, the algorithm may need **overflow-then-split** or another explicitly defined distribution rule.

## 9. Rule Relating Key Count and Child Count

For any internal node in a B-tree:

\[
\boxed{\text{number of children}=\text{number of keys}+1}
\]

for an internal node.

Example:

| Keys in node | Children if internal node |
|---:|---:|
| 1 | 2 |
| 2 | 3 |
| 3 | 4 |
| 4 | 5 |

Leaf nodes have no children; the formula above does not apply to leaves because leaves are the endpoints of the tree.

A node with `k` keys:

```text
          [ k1 | k2 | ... | kk ]
         /    |          |     \
       C0    C1         Ck-1   Ck

key(C0) < k1
k1 < key(C1) < k2
...
key(Ck-1) < kk
key(Ck) > kk
```

Each key separates an interval. This generalizes the BST invariant from two branches to multiple branches.

## 10. All Leaves Are at the Same Depth

A B-tree is **depth-balanced**: every leaf node lies at the same level.

Valid example:

```text
                 [ 20 | 40 ]
                /     |     \
             [10]   [30]   [50 | 60]
              / \     ...      /  |  \
         (leaves at the same depth)
```

Invalid example:

```text
                 [ 20 | 40 ]
                /     |     \
             [10]   [30]   [50]
              / \
            NIL  [5]

One path reached a leaf earlier than another.
```

In the second example, if one branch terminates before others, the leaf-depth invariant is broken. A B-tree does not balance by keeping left/right child heights nearly equal like AVL; it maintains **all leaves at the same level**, while minimum keys per node prevent height from growing too quickly.

## 11. The Root Is an Intentional Exception

If we mechanically apply regular-node minimum limits to the root, a single-node tree would be deemed invalid.

Standard rules:

- If the tree is non-empty, the root has at least one key.
- The root may have fewer than `t−1` keys (minimum degree) or `ceil(m/2)−1` keys (order max children).
- If the root is an internal node, it has at least two children.
- If the root is a leaf, it can contain from one up to the maximum number of keys.
- When an internal root is left with only one child after deletion, that child can be promoted to become the new root.
- If a leaf root loses its last key, the tree becomes empty.

```text
One-key root:
        [ 20 ]
        /   \
      ...   ...

Empty root after deleting last key:
        (empty tree)
```

The root has an exception because it has no parent to receive keys on splits or to borrow/merge with as a child node. Insertion/deletion algorithms must handle the root specially.

## 12. Example of a B-tree with Minimum Degree 2

With `t=2`, each regular node has from one to three keys. A valid tree:

```text
                   [ 20 | 40 ]
                  /     |     \
           [ 5 | 10 ] [ 25 | 30 ] [ 50 | 60 | 70 ]

Leaves at the same depth.
Root node has 2 keys and 3 children.
Each leaf node has from 1 to 3 keys.
```

Let's verify:

- Root has two keys, within `1..3`.
- Root has three children, matching `k+1`.
- Leaves have two, two, and three keys, all within `1..3`.
- Key intervals are properly ordered: left less than 20, middle between 20 and 40, right greater than 40.
- All leaves are at the same depth.

With `t=2`, if a regular node has three keys, it is **full**; if it has only one key, it is at minimum occupancy.

## 13. Example of Order 5 (Max Children = 5)

Under the order `m=5` convention:

- Regular nodes have at least two and at most four keys.
- Regular internal nodes have at least three and at most five children.
- The root can have one key if non-empty.

Example:

```text
                     [ 30 | 60 ]
                   /      |      \
           [10 | 20] [40 | 50] [70 | 80 | 90]

Root: 2 keys, 3 children.
Leaf nodes: 2, 2, 3 keys.
All leaves at the same depth.
```

If another text calls "order 5" **at most five keys**, do not apply this example directly. Ask for clarification or read the definition at the start of the text.

## 14. How Does a B-tree Store Keys and Pointers?

An internal node can be pictured as:

```text
Node:
    keys[0 .. k-1]       // sorted
    children[0 .. k]     // k+1 children if internal node
    leaf                 // whether it is a leaf
```

In databases, each key may be accompanied by:

- A row identifier or record pointer.
- A pointer to a child page (child page pointer).
- A compact value sufficient to partition keys.
- Metadata such as key count, leaf flag, and usage level.

A node is typically laid out to fit inside a **page/block** of a fixed size. Then the maximum number of keys depends on page size, key size, pointer size, and header overhead.

If a page has byte capacity `P`, header takes `H`, each key/record entry takes `K` on average, and each child pointer takes `C`, the number of keys `q` must roughly satisfy:

\[
H + qK + (q+1)C \le P
\]

This is a simplified estimation model; actual layouts may include a slot array, prefix compression, variable-length keys, and alignment.

**The order of a B-tree in real implementations is usually a consequence of page size and entry size**, not just an arbitrary theoretical number.

## 15. Why Does a B-tree Have Logarithmic Height?

Consider a B-tree of minimum degree `t`, with `t ≥ 2`. Let `h` be the number of edges from root to a leaf (root at depth 0).

For a tree of height `h` to have the fewest possible nodes:

- The root has at least one key and, if `h>0`, at least two children.
- Every internal node at subsequent levels has at least `t` children.
- Every non-root node has at least `t−1` keys.

Minimum keys per level:

| Level | Min nodes | Min keys at level |
|---:|---:|---:|
| 0 (root) | 1 | 1 |
| 1 | 2 | `2(t−1)` |
| 2 | `2t` | `2t(t−1)` |
| 3 | `2t²` | `2t²(t−1)` |
| ... | ... | ... |
| h | `2t^(h−1)` | `2t^(h−1)(t−1)` |

Summing them up:

\[
n \ge 1 + 2(t-1)(1+t+\cdots+t^{h-1})
\]

Since the geometric series sum is `(t^h−1)/(t−1)`:

\[
\boxed{n \ge 2t^h-1.}
\]

Hence:

\[
\boxed{h \le \log_t\left(\frac{n+1}{2}\right).}
\]

Therefore, height is `O(log_t n)`. Larger `t` means higher fanout and generally fewer levels.

## 16. Search Cost and Number of Page Reads

To search for key `q`, start at the root:

1. Find the position of `q` in the current node's key sequence.
2. If found, return the result.
3. If not found and the node is a leaf, conclude it does not exist.
4. If not found and the node is internal, pick the child corresponding to the key interval and descend.

Pseudocode:

```text
search(node, q):
    i = first index such that node.keys[i] >= q

    if i < node.key_count and node.keys[i] == q:
        return FOUND

    if node.is_leaf:
        return NOT_FOUND

    return search(node.children[i], q)
```

Each level reads one node. Since height `h=O(log_t n)`, the number of node/page accesses is:

\[
O(\log_t n).
\]

Comparison cost inside a node depends on the search method:

- Linear scan over `k` keys: `O(k)` comparisons per node.
- Binary search in the sorted key array: `O(log k)` comparisons per node.

If a node has high fanout and fits in a single page, **a single page read** fetches many keys at once. B-trees optimize page accesses; they do not make all CPU comparisons vanish.

## 17. B-tree vs. BST: How Do They Differ?

| Criterion | BST | B-tree |
|---|---|---|
| Keys per node | Usually 1 | Multiple sorted keys |
| Max children | 2 | Many, depending on degree/fanout |
| Balance | Plain BST is not self-balancing; AVL/RB have own rules | All leaves at same depth with occupancy bounds |
| Height | Can be `Θ(n)` if skewed | `O(log_t n)` when rules hold |
| Memory access | Usually across many small nodes | Large nodes suited for pages/blocks |
| Search | Go left/right per single key | Find interval in node then pick one of many children |
| Typical applications | In-RAM structures | Indexes and storage with large blocks/pages |

A B-tree is not merely a BST with extra children. **Minimum/maximum key bounds and equal leaf depth** are what create the height guarantee.

## 18. Defining Occupancy and Fill Ratio

Within a node, the current key count can be compared against the maximum key count to measure fill level:

\[
\mathrm{occupancy}(v)=
\frac{\mathrm{key\_count}(v)}{\mathrm{max\_keys}}.
\]

For example, in a B-tree of minimum degree `t=3`, max keys is five:

- A node with two keys: occupancy `2/5 = 40%` and at the minimum bound.
- A node with three keys: occupancy `3/5 = 60%`.
- A node with five keys: occupancy `100%`, full.

Occupancy describes a single node's utilization; it is not synonymous with a hash table's load factor. B-trees maintain a **minimum level** to prevent overly tall trees and a **maximum level** to guarantee a size bound per node/page.

A tree with many nodes near the minimum bound is still valid, provided all invariants hold. Actual key distribution depends on insert/delete history and split/borrow/merge strategies.

## 19. Relationship to Insertion and Splitting

The occupancy definition determines when a node must split.

With minimum degree `t`, a full node has `2t−1` keys. When descending into a full child node during insertion:

1. Create two child nodes from keys on either side of the median.
2. Push the `t`-th median key up to the parent.
3. Each new node retains `t−1` keys.
4. If the parent is full, splitting may continue upward.
5. If the root is full, create a new root with one median key and two children.

```text
Example t=2, splitting a full node:

       [ 10 | 20 | 30 ]
                │
              promote 20
                ▼
              [ 20 ]
             /      \
          [10]      [30]
```

In top-down insertion, the algorithm splits a full child **before descending into that child**, so the node receiving the new key still has space. Thus, a node with exactly `2t−1` keys is a clear full state.

For odd order `m` under the max-children convention, as explained in Section 8, the splitting strategy may need to allow temporary overflow before dividing. Therefore, read both the **occupancy definition and split algorithm** in the same document.

## 20. Relationship to Deletion, Borrowing, and Merging

During deletion, a non-root node may drop below the minimum key count. B-trees restore occupancy by:

- **Borrow/redistribute:** borrow a key from a sibling through the parent, while also transferring a corresponding child pointer if internal.
- **Merge:** merge the underflowing node with a sibling and pull the separator key from the parent into the new node.
- **Root shrink:** if the root loses its last key and has only one child left, promote that child to become the new root.

For example, at minimum degree `t=2`, a regular node needs at least one key. If a child node becomes empty, it is no longer valid; it must borrow or merge. This lesson focuses on definitions and degree conventions, but **occupancy bounds form the foundational condition for the deletion algorithm**.

## 21. Choosing B-tree Order in Practice

Picking the largest `t` is not always best. Degree/fanout depends on:

1. **Page/block size:** nodes must fit in the desired I/O unit.
2. **Key size:** long keys reduce how many entries fit on a page.
3. **Pointer size:** child page IDs or pointers consume space.
4. **Compression:** prefix compression or key truncation can increase fanout.
5. **Insert/delete rate:** average occupancy affects split/merge counts and stability.
6. **CPU cache:** overly large nodes can change key-scanning costs or cache misses.
7. **Workload:** lookups, range scans, inserts, deletes, and updates occur in different proportions.

In database management systems, practical order is usually derived from page size and entry size, then measured on the workload. Theoretical formulas explain trends, while benchmarks and page layout determine the suitable configuration.

## 22. Common Misconceptions

| Misconception | Why is it wrong? | Correct understanding |
|---|---|---|
| "Order 5 always means at most 5 keys" | Some texts define order as max children | Check the text's definition of `order` |
| "Order `m` equals minimum degree `t`" | The two parameters mean different things | Specify `m=max children`, `t=minimum degree` |
| "Every node needs at least `t−1` keys, including the root" | The root has an exception | A non-empty root needs at least one key |
| "A node with `k` keys has `k` children" | For internal nodes, child count is `k+1` | One key separates two intervals |
| "Leaves can be at different depths" | Breaks the B-tree balance invariant | All leaves share the same depth |
| "A B-tree is a binary tree" | Nodes can have more than two children | A B-tree is a multiway search tree |
| "Larger order makes every operation cheaper" | Nodes get larger and process more keys | Fanout reduces height but adds in-node work |
| "B-trees only optimize CPU comparisons" | A key goal is reducing page I/O | Measure both node/page accesses and in-node comparisons |
| "Odd order splits identically to minimum degree `t`" | Occupancy and overflow counts differ | Check the split algorithm for that exact convention |
| "A tree only needs correct key ordering" | It may violate occupancy or leaf depth | Verify all invariants |

## 23. Practice Exercises

**Exercise 1 — Minimum degree.** For a B-tree of minimum degree `t=3`, what are the minimum and maximum key counts of a non-root node? What are the minimum/maximum child counts of an internal node?

**Hint:** `2..5` keys; `3..6` children.

**Exercise 2 — Root exception.** A B-tree with `t=4` has only a root containing one key. Is the tree valid?

**Hint:** Yes. A non-empty root needs at least one key; the `t−1` bound applies to non-root nodes.

**Exercise 3 — Order max children.** With `m=6`, what are the maximum and minimum key counts of a regular node?

**Hint:** Max `5`; min `ceil(6/2)−1=2`.

**Exercise 4 — Comparing conventions.** When `m=8` is the maximum number of children, what is the corresponding minimum degree?

**Hint:** `m=2t`, so `t=4`.

**Exercise 5 — Odd order.** With `m=5` max children, why might splitting a node with four keys immediately before insertion fail to produce two child nodes each with at least two keys?

**Hint:** Promoting one median leaves only three keys to split between two sides; it cannot give both sides two keys. Temporary overflow to five keys followed by median split is needed so both sides get two keys.

**Exercise 6 — Child count.** An internal node has three keys. How many children must it have?

**Hint:** Four children, since child count equals key count plus one.

**Exercise 7 — Key intervals.** A node contains `[20 | 40 | 70]`. Which subtree must key `55` enter?

**Hint:** Interval `(40,70)`, i.e., child `C2` under 0-based indexing.

**Exercise 8 — Leaf depth.** A tree has every node satisfying occupancy, but one leaf is at depth 2 and another at depth 3. Is this a valid B-tree?

**Hint:** No. All leaves must be at the same depth.

**Exercise 9 — Height bound.** With `t=2`, if a tree has height `h=3` (edges from root to leaf), what is the minimum key count according to `2t^h−1`?

**Hint:** `2·2³−1=15`.

**Exercise 10 — Page layout.** If a page has `P=4096` bytes, header `H=64`, each key entry `K=16`, and each child pointer `C=8`, find the largest key count `q` satisfying `H+qK+(q+1)C≤P`.

**Hint:** `72+24q≤4096`, so `q≤167` (since `24·167=4008`, while `q=168` exceeds the limit).

**Exercise 11 — Root shrink.** After deletion, an internal root has only one child left and no keys. What should happen?

**Hint:** Promote the sole child to become the new root, setting its parent to NIL/None depending on implementation.

**Exercise 12 — Reading documentation.** A document states "order 5" without saying whether order is max keys or max children. Should you immediately apply `ceil(5/2)−1`?

**Hint:** Not yet. You must determine what order means first; the formula in this lesson applies only when `m` is max children.

## 24. Checklist for Reading or Designing a B-tree

Before using an order formula in a book, API, or source code, ask:

1. **What does "order" refer to?** Maximum children or maximum keys?
2. **Is there a minimum degree `t` parameter?** If so, under which formula is `t` the minimum degree?
3. **What is the maximum number of keys?** `2t−1` or `m−1` under the chosen convention?
4. **What is the minimum key count of a regular node?**
5. **What exceptions apply to the root?** How are a leaf root, internal root, and empty tree represented?
6. **Does child count equal key count plus one?** For internal nodes, it must be `k+1`.
7. **Are all leaves at the same depth?**
8. **Are keys inside nodes and child intervals sorted properly?**
9. **If order is odd, does splitting occur before or after overflow?**
10. **Does node size fit inside a page/block?**
11. **Is the measured cost CPU comparisons, node visits, or page I/O?**
12. **Do insert/delete algorithms use the exact same occupancy convention?**

## 25. Summary

**A B-tree is a multiway search tree whose nodes contain multiple sorted keys, whose subtrees partition the key domain, and whose leaves all lie at the same depth.** Minimum/maximum key bounds keep the tree balanced and guarantee logarithmic height; high fanout reduces the number of nodes/pages accessed during search.

When discussing order, state the convention clearly. With **minimum degree `t`**, regular nodes have `t−1..2t−1` keys and `t..2t` children if internal. With **order `m` as max children**, regular nodes have `ceil(m/2)−1..m−1` keys and `ceil(m/2)..m` children if internal. The root has an exception: a non-empty tree requires at least one key; an internal root requires at least two children. The two conventions match directly when `m=2t`.

In particular, odd orders may require a split-after-overflow strategy, whereas minimum degree `t` typically uses split-before-descent on full `2t−1`-key nodes. **Never apply formulas based solely on the word "order"**: determine maximum children, maximum keys, minimum bounds, and root exceptions before analyzing or implementing a B-tree.

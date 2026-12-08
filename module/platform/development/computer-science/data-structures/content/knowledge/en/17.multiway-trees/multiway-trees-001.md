# Motivation for Grouping Multiple Keys and Pointers in a Single Node

## 1. When Descending a Tree Costs a Disk Read

A binary search tree typically places **one key and two child links** in each node. This representation is simple, but if millions of keys are stored on disk or across memory pages, a search operation may have to traverse very many nodes.

In main memory, following a pointer can be relatively cheap if the data resides in cache. However, for an index larger than RAM, moving from one node to another may trigger a page read (*page I/O*) from storage. The latency of a single page read is usually orders of magnitude larger than a few integer comparisons.

A key idea is to **group multiple separator keys and multiple child pointers into the same node**. Instead of each node having only one key and two branches, a *multiway node* can hold a sorted array of keys and an array of pointers to multiple subtrees.

When a node has many branches, each node read allows selecting among many key intervals. The search path can therefore become significantly shorter. This is the foundational motivation behind **multiway search trees**, especially B-trees and B+ trees used in database management systems, file systems, and large indexes.

In the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson explains why grouping keys and pointers in the same node is beneficial, how key intervals are partitioned, and the trade-offs among branching factor, node size, in-node search cost, and tree height. We also relate this design to arrays, linked lists, stacks, queues, hash tables, binary trees, heaps, and graphs.

**After this lesson, you will be able to:**

1. Explain the limitations of binary trees when data spans many storage pages.
2. Describe a multiway node with `k` separator keys and `k+1` child pointers.
3. State the invariant regarding key ordering and the value interval of each subtree.
4. Analyze how a large branching factor reduces height and page reads.
5. Compare linear scan and binary search inside a node.
6. Understand why a full node needs to *split* and why node occupancy rules keep the tree balanced.

## 2. The Cost of Binary Trees at Large Data Scale

In a binary BST, each node has one key, one left pointer, and one right pointer. For a balanced tree with `n` keys, the height is roughly `O(log₂ n)`. That is a good guarantee on the number of comparisons.

However, if each node resides in a separate location on disk, a search path may still need to read many different nodes. Each small node holds only one key, so although a fixed-size disk page can hold many nodes, pointers can lead to different pages, causing many random I/Os.

Suppose an index has about one million keys:

- A balanced binary tree needs about 20 levels to go from the root to a leaf.
- If each node is on a separate page and there is no cache, a search might need to read nearly 20 pages.
- If a node groups hundreds of keys and their corresponding pointers, the height can drop to just a few levels.

The numbers above are only illustrative of scale. Actual cost depends on node layout, page size, cache, occupancy level, and the number of keys per node.

### 2.1. The Number of Comparisons Is Not Always the Main Cost

In in-RAM algorithm analysis, we usually count comparisons or element accesses. For disk-based data structures, we need to distinguish:

- **CPU work:** comparing keys, computing indices, shifting elements within a node.
- **Memory access:** reading data from RAM or cache.
- **Page I/O:** reading/writing a storage page.

A design that performs a few more comparisons within a single page but eliminates many page reads can be significantly faster. That is why multiway trees are well-suited for external-storage indexes.

## 3. What Does a Multiway Node Contain?

A multiway search node may contain:

- An array of separator keys sorted in ascending order.
- An array of pointers to subtrees.
- Control fields such as the number of keys currently in use, a leaf flag, or link metadata.

If a node has `k` separator keys, it has at most `k+1` subtrees:

\[
\boxed{\text{k keys} \quad\Longleftrightarrow\quad \text{k+1 pointers}}
\]

Example of a node with three keys:

```text
             [ 20 | 40 | 60 ]
             /    |    |    \
            C0   C1   C2    C3

C0: key < 20
C1: 20 < key < 40
C2: 40 < key < 60
C3: key > 60
```

The keys in the node act as **interval boundaries**. Each pointer leads to a region containing keys belonging to the corresponding interval.

A node may contain fewer than the maximum allowed number of keys. In a B-tree, minimum/maximum key count rules prevent the tree from becoming overly sparse and maintain balance.

### 3.1. Why Do `k` Keys Need `k+1` Children?

One key divides the value axis into two intervals. Two keys divide it into three intervals; in general, `k` sorted boundaries create `k+1` intervals:

```text
No keys:             1 interval

         20
       C0  C1         2 intervals

      20     40
     C0 C1  C2       3 intervals

   20    40    60
  C0 C1  C2   C3     4 intervals
```

Each interval needs one pointer to continue searching in the corresponding subtree. If a pointer is missing, one key region will have nowhere to be stored.

## 4. Ordering Invariant in a Multiway Node

Suppose a node has keys:

\[
k_1 < k_2 < \dots < k_r.
\]

The node has subtrees:

\[
C_0,C_1,\dots,C_r.
\]

The search invariant is:

- Every key in `C0` is less than `k1`.
- For `1 ≤ i < r`, every key in `Ci` lies between `ki` and `k(i+1)`.
- Every key in `Cr` is greater than `kr`.

In shorthand:

\[
C_0 < k_1 < C_1 < k_2 < \dots < k_r < C_r.
\]

The notation `Ci < ki` means every key in subtree `Ci` is smaller than key `ki`, not comparing a pointer to a number.

### 4.1. Routing Example

For the node `[20 | 40 | 60]`:

| Search key | Decision |
| ---: | --- |
| 12 | Descend into `C0` |
| 20 | Found directly in the node |
| 31 | Descend into `C1` |
| 50 | Descend into `C2` |
| 60 | Found directly in the node |
| 75 | Descend into `C3` |

If the key equals a separator key, the algorithm can find it directly at the node. Otherwise, it selects the exact single subtree to continue.

### 4.2. The Invariant Applies Recursively Across the Entire Tree

Each subtree must also obey the key interval rules imposed by its parent node. It is not enough for keys within a node to be sorted if a descendant lies outside an ancestor's interval.

For example, if `C1` of `[20 | 40 | 60]` contains key `45`, the structure is invalid because `C1` may only contain keys in `(20, 40)`, even if `45` happens to be ordered relative to its immediate parent below.

## 5. Example of a Multiway Search Tree

Consider a 3-way search tree (at most 3 children), where each node has at most two keys and three children:

```text
                    [ 30 | 60 ]
                   /     |     \
              [10|20] [40|50] [70|80]

Intervals:
  C0: less than 30
  C1: from 30 to less than 60
  C2: greater than 60
```

In the diagram, child nodes are simplified for readability; each leaf node holds keys within the interval specified by its parent. For example:

- Search `15`: check `[30 | 60]`, choose the left subtree, then search in `[10 | 20]`.
- Search `45`: choose the middle subtree, found in `[40 | 50]`.
- Search `75`: choose the right subtree, found in `[70 | 80]`.

One read of the root node selects **one of three intervals**. If a node has more keys and children, a single read can select among dozens or hundreds of intervals.

### 5.1. Multiple Keys in One Node Does Not Mean Duplicate Keys

In a multiway search tree, separator keys within the same node are typically **distinct and sorted**. Rules for handling duplicate keys still need to be defined according to semantics:

- Reject/ignore duplicate keys.
- Store an occurrence count or bucket at the key.
- In a B+ tree, an internal separator key may be a copy of the smallest/largest key of a leaf region depending on convention, while the actual record resides in the leaf.

One must not infer that grouping multiple keys in a node automatically resolves all duplicate-key cases.

## 6. Branching Factor (Fanout)

**Fanout** is the maximum or average number of child branches a node can open, depending on the defining context.

For a node with at most `m` children, a full node typically has at most `m-1` separator keys. A multiway tree with large fanout can expand rapidly at each level:

```text
Fanout 2:                 Fanout 4:

          A                         [A|B|C]
         / \                     /    |   |   \
        B   C                  C0    C1  C2   C3
       / \ / \                 / \   ...       ...
      ... ...                 many nodes at next level
```

If every node in a full tree has `m` children, the maximum number of nodes at level `i` is `m^i`. The maximum total number of nodes up to level `h` is:

\[
1+m+m^2+\dots+m^h=\frac{m^{h+1}-1}{m-1}.
\]

A multiway node can therefore sharply reduce the number of levels needed compared to a binary tree.

**Caution:** a large maximum fanout does not by itself guarantee logarithmic tree height. A multiway tree can still become skewed if nodes only have one child across many levels. Balancing mechanisms and minimum occupancy rules like those in a B-tree are required.

## 7. Height Decreases as Fanout Increases

To build intuition, suppose a tree is nearly full and each node has about `m` children. With `n` keys, the number of search levels tends to be on the order of:

\[
\boxed{h=O(\log_m n)}.
\]

Comparing bases:

| Fanout `m` | Approximate levels to branch to 1,000,000 regions |
| ---: | ---: |
| 2 | 20 |
| 4 | 10 |
| 16 | 5 |
| 64 | 4 |
| 256 | 3 |

This is the intuitive calculation `ceil(log_m n)`, not an exact formula for every tree. Actual height also depends on keys per node, occupancy level, root exceptions, and how levels are defined.

### 7.1. Height Guarantee of B-trees

B-trees combine large fanout with occupancy constraints:

- A non-root node must have at least a minimum number of children.
- A node must not exceed the maximum number of children.
- All leaves are at the same depth.
- The root node has an exception rule when the tree is small.

By enforcing both a **maximum fanout** and a **minimum fanout**, every level of a B-tree has controlled expansion. With minimum degree `t ≥ 2`, height grows as `O(log_t n)` (constant details depend on degree definitions and height conventions).

## 8. Motivation for Storing Multiple Keys and Pointers in the Same Node

### 8.1. Leveraging Each Page Read

Disks and many storage systems transfer data in fixed-size **blocks/pages**. If a node is designed to fit within a page, reading the node brings all of its separator keys and pointers into RAM at once.

After reading the page, the CPU compares the search key against multiple keys in the node and picks one pointer. Thus, a single I/O distinguishes among many intervals instead of just two intervals like a binary BST node.

### 8.2. Increasing Locality

Keys inside a node are typically stored in a contiguous array. The CPU can:

- Read multiple nearby keys within cache.
- Use binary search or linear scan.
- Avoid following a separate pointer for each individual small key.

This is **locality of reference**: data used together is located close together in storage.

### 8.3. Reducing Levels and I/O Operations

If one page can hold hundreds of keys and pointers, the tree may only need a few levels to route across a massive dataset. The number of page reads along a search path decreases with height.

In the *external-memory model*, we typically care about the number of blocks/pages transferred between storage and RAM. A properly designed B-tree can search with a logarithmic number of I/Os in the base of the fanout, often written `O(log_m n)`.

## 9. Trade-off: Bigger Nodes Are Not Always Better

Grouping many keys and pointers gives high fanout, but it also increases work inside the node:

- More keys must be compared.
- During insertion/deletion, a segment of keys and pointers may have to be shifted in the array.
- Larger nodes can exceed the page size or cache line.
- If a node uses only a tiny fraction of its capacity, memory is wasted.
- When a node is full, it must split and update its parent.

The design needs to choose a node size so that **one node fits the desired I/O unit or cache region**, while keeping fanout sufficiently high and in-node operation cost acceptable.

### 9.1. Linear Scan or Binary Search Inside a Node?

With `k` sorted keys:

- Linear scan to find a key or matching interval takes `O(k)` comparisons.
- Binary search takes `O(log k)` comparisons.

However, when `k` is small or the data fits within a cache line, linear scan can be faster due to sequential access, fewer branches, and ease of vectorization. You cannot conclude binary search is always faster solely from Big-O.

In the I/O model, if the entire node resides in a page that has already been read, performing extra CPU comparisons is usually cheaper than reading another page. This is why high fanout can be advantageous even when more keys must be compared.

## 10. Example of Computing Node Size Based on a Page

Suppose an illustrative page has size `4096` bytes. Assume:

- Header: 32 bytes.
- Each separator key: 8 bytes.
- Each child pointer: 8 bytes.
- A full node has `m` children and `m-1` keys.

Space required:

\[
32+8(m-1)+8m=16m+24.
\]

Condition to fit in one page:

\[
16m+24\le4096.
\]

\[
m\le254.5.
\]

Under these simplified assumptions, we can choose at most `m=254` children and `253` separator keys in a full node.

This is only an **illustrative estimate**, not a universal configuration or recommendation for all systems. Real implementations must also account for variable-length keys, page pointers, slot directories, metadata, alignment, checksums, page versions, free space for updates, and storage requirements.

### 10.1. What If Keys Have Variable Length?

If keys are strings, each key may occupy a different number of bytes. Then the number of keys in a page is no longer a simple fixed value from the formula above. The system may:

- Use a slot directory to point to data regions inside the page.
- Store prefix keys or truncated separators in internal nodes.
- Keep large records in a separate area and store only short keys/identifiers in the index.
- Split a page when there is no longer enough space for a new entry.

The important point remains **managing node space**, not just counting keys.

## 11. Searching Inside a Multiway Node

Suppose a node stores `keys = [20, 40, 60]` in ascending order:

1. Compare the search key with the keys in the node.
2. If equal to a key, return the found position.
3. If not equal, determine the interval to which the key belongs.
4. Follow the pointer at that interval's index.

### 11.1. Pseudocode

```text
SEARCH(node, key):
    i = first index where node.keys[i] >= key

    if i < key count and node.keys[i] == key:
        return FOUND at node, i

    if node is leaf:
        return NOT_FOUND

    return SEARCH(node.children[i], key)
```

The index `i` is precisely the appropriate child index because `k` keys form `k+1` intervals. If all keys in the node are smaller than the search key, `i=k` and we follow the last child.

### 11.2. Implementing In-Node Search in Python

The example below illustrates node structure and routing. It does not yet implement B-tree split/merge operations.

```python
from bisect import bisect_left


class MultiwayNode:
    def __init__(self, keys=None, children=None, leaf=True):
        self.keys = list(keys or [])
        self.children = list(children or [])
        self.leaf = leaf


def search_multiway(node, key):
    while node is not None:
        # keys must be sorted in ascending order.
        i = bisect_left(node.keys, key)

        if i < len(node.keys) and node.keys[i] == key:
            return node, i

        if node.leaf:
            return None

        # A node with r keys must have r+1 children.
        if len(node.children) != len(node.keys) + 1:
            raise ValueError("Internal node has invalid number of children")

        node = node.children[i]

    return None
```

`bisect_left` returns the first index whose key is not less than `key`. If the key matches at that index, we found it; otherwise, that index is also the pointer of the interval to descend into.

### 11.3. Structural Conditions of a Node

In the standard multiway node model:

- `keys` are sorted in ascending order.
- No duplicate keys within the same node if the policy enforces unique keys.
- Internal nodes have `len(children) = len(keys) + 1`.
- Leaf nodes have no children.
- Each subtree satisfies its corresponding key interval.

An implementation may use a fixed-allocation array with unused slots; in that case, a `key_count` field is needed to distinguish valid elements from empty slots. The Python example above uses lists whose lengths equal the active key count, so that field is not needed.

## 12. Insertion and Node Splitting When Out of Space

If a node has a maximum capacity of `m-1` keys, when an insertion exceeds that limit, the node must be **split**.

Basic B-tree idea:

1. Choose the median key of the sequence after or before insertion depending on the implementation strategy.
2. Promote the median key up to the parent node as a separator key.
3. Keys smaller than the median stay in the left node.
4. Keys larger than the median move to the right node.
5. Partition the corresponding children across the two new nodes.
6. If the parent is also full, continue splitting upward.
7. If the root splits, create a new root; the tree height increases by one level.

```text
Before split:

          [ 10 | 20 | 30 | 40 | 50 ]

Choose middle key 30:

                 [ 30 ]
                /     \
           [10 | 20] [40 | 50]

Key 30 is promoted to the parent as a separator.
```

The figure above is a conceptual diagram for a node with five keys. Actual split details depend on tree degree/order, insertion rules, and handling even/odd key counts. In a B-tree, keys in parent nodes are data keys; in a B+ tree, separator keys in internal nodes can be routing copies while full records reside at the leaves.

### 12.1. Why Doesn't a Split Break Ordering?

Before the split, keys are already ordered:

\[
k_1<k_2<\dots<k_r.
\]

We choose a middle key as a separator. All keys in the left node are smaller than the separator; all keys in the right node are larger than the separator. Promoting the separator to the parent divides the parent's old interval into two new sub-intervals. If children are partitioned accurately according to intervals, the search invariant is preserved.

### 12.2. Splits Can Propagate to the Root

If the parent is full when receiving a separator, it must also split. A chain of splits can traverse multiple levels, but in a balanced tree, the number of levels is logarithmic in the number of keys. When the root splits, a new root with two children is created and the height increases by exactly one.

This mechanism allows multiway trees to grow while keeping height controlled.

## 13. Occupancy: Why Is a Minimum Key Count Needed?

If only a maximum key count is enforced, an algorithm could still produce many nearly empty nodes. Then the effective fanout drops, height increases, and the benefit of grouping keys diminishes.

B-trees typically enforce these rules:

- Every non-root node has at least a minimum number of keys.
- Every node has at most a specified maximum number of keys.
- The root has an exception when the tree is small or has only one node.
- All leaves are at the same depth.

The concept of **occupancy** describes how much of a node's capacity is utilized. A node may be full, half-full, or at the minimum allowed level.

For a B-tree of minimum degree `t`:

- A non-root node has at least `t-1` keys.
- A node has at most `2t-1` keys.
- A non-root internal node has from `t` to `2t` children.

The root has its own rules. Different definitions of "order" in the literature may use `m` as the maximum number of children or `t` as the minimum degree; you must read the convention carefully before applying formulas.

### 13.1. Relating Occupancy to Height

Because every non-root node has a minimum number of children, the tree cannot stretch out by creating many single-child nodes. Each level must expand by at least a certain factor. Combined with all leaves being at the same depth, we get a logarithmic guarantee in the number of keys.

**A node with multiple keys but without occupancy/balance rules is not guaranteed to be a balanced tree.** High fanout is only potential; split, merge, and key-redistribution rules preserve that potential throughout the lifetime of the data.

## 14. Why Do Storage Systems Use B-trees and B+ Trees?

### 14.1. Database Indexes

An index needs to locate records by key and may support:

- Exact key lookup.
- Finding keys greater/less than a threshold.
- Scanning a key range in order.
- Traversing consecutive records.

B-trees and B+ trees group multiple keys and pointers in a single node to reduce page accesses when descending from root to leaf.

### 14.2. B+ Trees and Leaf Links

In a B+ tree, internal nodes mainly hold separators and routing pointers; data or record pointers typically reside in the leaves. Leaves are commonly linked together for sequential range scans:

```text
              [ 30 | 60 ]
             /     |     \
            ...   ...   ...

Leaves:
[10, 20] → [30, 40, 50] → [60, 70, 80]
```

Leaf linking supports range queries: after locating the starting leaf, we can move sequentially across neighboring leaves instead of returning to the root for each key.

A B+ tree is a specific variant; not every multiway tree is a B+ tree. Do not confuse the **multiway node concept** with the full set of rules of a specific variant.

### 14.3. File Systems

File systems may use multiway trees or similar index structures to map names, inode numbers, data extents, or metadata keys. The goal remains limiting block reads and supporting ordered queries when needed.

## 15. Comparing Binary Nodes and Multiway Nodes

| Criterion | Binary BST Node | Multiway Node |
| --- | --- | --- |
| Keys per node | Usually 1 | Multiple separator keys |
| Max children | 2 | Can be much greater than 2 |
| Routing method | Compare one key then go left/right | Compare multiple separators then pick an interval |
| Number of levels | Can be tall if `n` is large | Can be shallow due to large fanout |
| Node memory | Few keys, few pointers | Many keys, many pointers, and metadata |
| In-node search | One comparison per level | Scan or binary search in key array |
| Node update | Replace one link | May shift keys/pointers or split |
| Typical applications | In-RAM trees, ordered structures | Paged indexes, external storage, databases |

### 15.1. Comparison with Hash Tables

Hash tables typically offer `O(1)` expected time for exact key lookups, but they do not naturally maintain key ordering and are inconvenient for range queries.

Multiway trees like B-trees/B+ trees are typically suitable when you need:

- Ordered key traversal.
- Lower-bound / upper-bound lookups.
- Range queries.
- Fewer page reads for large indexes.

No single structure is best for every workload. Choose based on query types, data size, memory, storage device, and update requirements.

## 16. Complexity Analysis

Let:

- `n`: number of stored keys.
- `m`: maximum number of children of a node (maximum fanout).
- `h`: tree height measured in edges.
- `k`: actual number of keys in a node, with `k ≤ m-1`.

### 16.1. Search

Search visits at most one node per level, so the number of accessed nodes is `O(h+1)`.

If searching inside each node uses binary search, the in-node comparison cost is `O(log m)`. Total comparisons under this model:

\[
O((h+1)\log m).
\]

For a balanced tree with large maintained fanout and height `O(log_m n)`, the number of node/page reads is:

\[
\boxed{O(\log_m n)}.
\]

In the RAM model, if `m` is treated as a constant due to fixed node size, search operations remain logarithmic in `n`; the main advantage of multiway nodes on disk is **reducing I/O operations**.

### 16.2. Insertion

Insertion finds the target leaf, then places the key and pointer in the right position. If the node is not full, it may shift up to `O(m)` elements inside the node. If the node is full, splits can propagate up to the parent.

With fixed fanout based on page size and a balanced tree:

- Levels traversed: `O(log_m n)`.
- Work within a node: up to `O(m)` for linear array shifting, or `O(log m)` to locate the position before shifting.
- Splits per insertion: at most proportional to height `O(log_m n)`.

In the RAM model with fixed `m`, insertion time remains logarithmic in `n`; in the I/O model, the number of pages read/written along the path is also logarithmic in fanout.

### 16.3. Space

- Keys: `O(n)` total.
- Nodes and pointers: `O(n)` by node count when occupancy is maintained.
- Single node: `O(m)` maximum capacity.
- Search path: `O(h)` if storing ancestor stack for updates.
- Auxiliary space on split: implementation-dependent; may allocate one new node and `O(m)` temporary variables.

## 17. Common Mistakes

### Mistake 1 — Thinking a multi-key node has the same number of children

With `k` separator keys, a node needs `k+1` intervals and at most `k+1` children. Not `k` children.

### Mistake 2 — Not keeping keys sorted inside a node

If keys are unsorted, binary search cannot be used and child intervals cannot be determined correctly.

### Mistake 3 — Checking keys only against immediate separators

Every key in a subtree must satisfy the intervals imposed by **all ancestor separators**.

### Mistake 4 — Thinking large fanout automatically guarantees balance

A multiway tree can still skew. B-trees require occupancy rules, split/merge, and equal leaf depth.

### Mistake 5 — Choosing a node larger than the page size

If a node does not fit in the intended I/O unit, reading it may require multiple pages and lose the single-read benefit.

### Mistake 6 — Ignoring the shifting cost inside a node

Contiguous key arrays provide good locality, but inserting/deleting in the middle may require shifting many elements.

### Mistake 7 — Confusing comparison count with page read count

Binary search inside a node may take `O(log m)` comparisons while still using data from a single already-read page.

### Mistake 8 — Failing to propagate splits to the parent

Parent nodes can also be full. Splitting only the leaf without updating parent separators and pointers breaks the search structure.

### Mistake 9 — Not distinguishing B-trees from B+ trees

B-trees can store records in internal nodes; B+ trees usually store records in leaves and separators in internal nodes. Search and range scan details differ.

### Mistake 10 — Failing to define duplicate-key handling

Equivalent keys may be rejected, counted, grouped in buckets, or disambiguated with secondary keys. The policy must be consistent across insert, search, delete, and split.

## 18. Checking Multiway Node Invariants

For an internal node with `k` keys:

1. Keys are sorted in ascending order.
2. No duplicate keys if the policy requires unique keys.
3. Exactly `k+1` valid child pointers in the standard internal node model.
4. Every subtree lies within the interval defined by its two adjacent separators.
5. No subtree is omitted or pointed to from two wrong positions in the same tree.
6. Actual key count does not exceed node capacity.
7. For a B-tree, non-root nodes meet minimum occupancy; all leaves are at the same depth.

When testing a tree, besides finding inserted keys, verify:

- Inorder (or corresponding ordered traversal) yields an ascending key sequence.
- Counted keys match metadata.
- Every key lies in the correct interval.
- No node exceeds capacity.
- Leaf heights are equal if the structure requires B-tree-style balance.

## 19. Self-Check Exercises

**Exercise 1 — Child count.** A node has 5 separator keys. How many intervals does it need and what is its maximum number of children?

**Exercise 2 — Routing.** A node has keys `[20, 40, 60]`. Which subtree does key `55` enter? How is key `60` handled?

**Exercise 3 — Invariant.** Given node `[20, 40, 60]`, why cannot key `45` be placed in subtree `C1`? Which interval does it belong to?

**Exercise 4 — Fanout.** A nearly full tree has fanout 16. Compared to fanout 2, how does the number of levels to branch to one million regions change under the logarithmic estimate?

**Exercise 5 — Page size.** Assuming a 4,096-byte page, 32-byte header, 8-byte key, and 8-byte pointer, calculate the maximum number of children using `32 + 8(m-1) + 8m ≤ 4096`.

**Exercise 6 — In-node search.** For `k` keys, compare the number of comparisons of linear scan and binary search. When might linear scan still be faster?

**Exercise 7 — Split.** A node contains `[10, 20, 30, 40, 50]` and must split around the middle key. Which key is promoted to the parent? Which keys remain in the two new nodes?

**Exercise 8 — Occupancy.** Why can capping only the maximum keys without a minimum bound lead to tall trees and wasted pages?

**Exercise 9 — B-tree and B+ tree.** State the difference in where records are stored and the benefit of leaf links in a B+ tree.

**Exercise 10 — I/O model.** A search traverses 4 nodes, each fitting in one page. How many page reads occur if there is no cache? Why does the number of comparisons inside a node not necessarily increase the number of page reads?

**Exercise 11 — Structure selection.** A system needs exact lookups and scanning of all keys in `[a,b]` on a dataset larger than RAM. Why is a B+ tree usually better suited than a hash table?

**Exercise 12 — Fanout limits.** Why isn't increasing fanout indefinitely an optimal strategy? Name at least three costs that grow with node size.

### Selected Answer Hints

- **Exercise 1:** 6 intervals and at most 6 children.
- **Exercise 2:** `55` goes to `C2` (between 40 and 60); `60` is found directly in the node.
- **Exercise 3:** `C1` only holds keys between 20 and 40; `45` belongs to `C2`.
- **Exercise 4:** about 20 levels with fanout 2, about 5 levels with fanout 16 via `ceil(log_m 1,000,000)`.
- **Exercise 5:** `16m + 24 ≤ 4096`, so `m ≤ 254.5`; at most 254 children and 253 keys under these assumptions.
- **Exercise 6:** linear `O(k)`, binary search `O(log k)`; linear can perform well for small nodes, contiguous data in cache, and fewer branch mispredictions.
- **Exercise 7:** promote `30` to parent; left node `[10, 20]`, right node `[40, 50]`.
- **Exercise 8:** many sparse nodes reduce effective fanout, increasing tree levels and pages read.
- **Exercise 9:** B+ trees keep records at leaves and separators in internal nodes; leaf links support sequential range scans.
- **Exercise 10:** 4 page reads if each node is a page and the cache is cold; comparisons within an already-read page do not require reading another page.
- **Exercise 11:** B+ trees maintain order and support bound lookup followed by leaf scanning; hash tables have no natural key order.
- **Exercise 12:** larger nodes increase comparisons, key/pointer shifting cost, cache pressure, split time, and can exceed page size.

## 20. Key Takeaways

A multiway node groups **multiple sorted separator keys** and **multiple child pointers** into a single unit. With `k` keys, there are `k+1` value intervals and at most `k+1` subtrees; the ordering invariant ensures every key routes to the right interval. Large fanout expands the tree rapidly per level, reducing height and especially cutting page reads when data resides outside RAM. In return, search must process multiple keys per node, insertions/deletions may shift elements, and full nodes must split. Large fanout delivers its benefits only when paired with a node size tailored to pages/cache and occupancy/balance rules such as in B-trees or B+ trees.

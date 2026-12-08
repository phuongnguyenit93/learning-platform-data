# Vector Tries and Immutable Indexed Sequences

An immutable sequence preserves its contents after creation. When an element needs to be replaced or a new element added, the program creates a new version; the old version can still be read. Immutable linked lists handle prepending and tail sharing well, yet accessing elements by index requires walking nodes sequentially. If an application needs both to preserve multiple versions and to access elements by index efficiently, a **persistent vector** is a suitable choice.

A persistent vector is commonly built using a **vector trie**: a high-branching tree in which bit chunks of the index determine the branch to traverse. On an update, the structure copies only the nodes along the path to the modified element and shares the remaining branches. Multiple versions can therefore share most of their data while maintaining independent states.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training you to read invariants and evaluate time and memory complexity to select suitable structures. Vector tries combine ideas from arrays, trees, and structural sharing to balance indexed access and version-creation costs.

## 1. Why Do We Need Immutable Indexed Sequences?

A standard mutable array typically offers O(1) indexed access, yet to keep the old version after every update, the simple way is to copy the entire array. With n elements, a single change can require O(n) time and O(n) new memory.

An immutable linked list has O(1) prepend cost and great tail sharing. However, to read the element at index i, you must follow i links, taking O(i) time. It does not fit if an application frequently accesses or updates arbitrary positions.

A persistent vector aims to combine both traits:

- Indexed element access in O(log_B n) time, where B is the tree's branching factor.
- Updating a position creates new nodes only along the path, while unchanged branches are shared.
- Appending to the end usually has amortized O(1) cost thanks to a bounded-size tail region.

With a large branching factor such as 32, tree height is small in practice. Access is not O(1) asymptotically, yet the number of levels is typically just a handful of steps.

## 2. What Is a Vector Trie?

A trie is a tree whose paths are chosen from parts of a key. For a vector trie, the key itself is the element index. Instead of using one bit per level, the tree usually uses a group of bits to select one out of B branches.

A popular design chooses:

~~~text
B = 32
bits_per_level = 5
~~~

Because `2^5 = 32`, each level uses 5 bits of the index to pick one branch out of up to 32 branches. Internal nodes can hold up to 32 child references; leaf nodes hold up to 32 values.

Simple diagram:

~~~text
                 root
          /        |        \
       child0    child1    child2 ...
        /           \
    leaf nodes     leaf nodes
      /                 \
 [32 values]         [32 values]
~~~

This is a tree branching by index chunks. A vector of n elements is partitioned into leaf blocks; upper nodes route to the block holding the position to access.

### 2.1. Splitting an Index into Bit Chunks

With `B = 32`, each level uses 5 bits. At a level with shift `shift`, the branch index is computed conceptually as:

~~~text
child_index = (i >> shift) AND 31
~~~

Descending to a lower level decreases `shift` by 5. At a leaf, the lowest 5 bits select the position inside the block:

~~~text
leaf_offset = i AND 31
~~~

For example, index 1,234 is represented in binary and split into 5-bit groups. Each group selects one branch at one level; the lowest group picks the slot in the leaf. No sequential element-by-element comparison is needed.

### 2.2. Routing Invariants

At each level, a node represents an index range. Each child branch corresponds to a contiguous sub-block within that range. When accessing index i, the algorithm must select the exact branch containing i.

Key invariants:

1. All versions use the same rule to split indices into bit chunks.
2. A child branch contains only positions belonging to the range that branch represents.
3. Leaf nodes store values at their exact index offset.
4. Nodes already shared with other versions are not modified after publication.
5. Elements beyond the vector's size must not be accessed even if the branch or physical slot has been allocated.

## 3. Practical Structure: Trie and Tail

Persistent vectors usually do not put every element into the trie. They keep a **tail** region for up to B trailing elements. The tail is a small array holding the end of the current vector.

The reason for using a tail: new elements are most commonly appended to the end. If the tail still has room, `append` only needs to create a new tail containing the extra element; the tree does not have to change.

The model includes:

- **count:** total number of elements.
- **shift:** height or bit level used for routing in the trie.
- **root:** root of the tree holding blocks preceding the tail.
- **tail:** small array holding up to B trailing elements.

If the tail holds t elements, the first index in the tail is `tail_start = count - t`. Every index from `tail_start` to `count - 1` is read from `tail`; smaller indices are routed through the trie.

~~~text
Vector
  count
  shift
  root
   |
   v
  trie --------> leaf blocks before tail
  tail --------> [trailing elements ...]
~~~

The tail can be empty when the vector is empty or when trailing elements have just been pushed into the trie according to implementation rules. Boundary details depend on the implementation; what matters is that every valid index is classified accurately between the trie and the tail.

### 3.1. Why Does the Tail Make Append Fast?

If the tail has fewer than B elements, `append` creates a new tail by copying at most B values and adding the new element. Because B is fixed, the amount of copying is bounded by a constant.

When the tail is full, the old tail block is pushed into the trie as a leaf node; the new element starts a new tail. Pushing the block into the tree may require copying the path from the root to the new block's spot, and sometimes increasing tree height. These occurrences take O(log_B n), yet happen only once every B added elements. Therefore, `append` has amortized O(1) cost for a fixed B in a vector trie design with a tail.

## 4. Indexed Element Access

The `get(i)` operation validates the index, then chooses either `tail` or `trie`:

1. If i lies in the tail, read `tail[i - tail_start]` directly.
2. If i lies before the tail, descend from `root` down branches using bit chunks of i.
3. At the leaf node, retrieve the value at offset `i AND (B - 1)`.

Conceptual pseudocode for the trie portion:

~~~text
array_for(root, shift, i):
    node = root
    while shift > 0:
        slot = (i >> shift) AND (B - 1)
        node = node.children[slot]
        shift = shift - bits_per_level
    return node.values

get(vector, i):
    if i < 0 or i >= vector.count:
        return OUT_OF_RANGE

    if i >= tail_start(vector):
        return vector.tail[i - tail_start(vector)]

    leaf = array_for(vector.root, vector.shift, i)
    return leaf[i AND (B - 1)]
~~~

With `B = 32`, `bits_per_level = 5`. The number of nodes traversed is proportional to trie height, i.e., O(log_B n). If the element is in the tail, the operation is O(1).

## 5. Updating a Position Without Mutating Old Versions

This operation is commonly called `set`, `assoc`, or `update`. If i lies in the tail, create a copy of the tail, replace the exact slot, and return a new vector sharing the same `root`. If i lies in the trie, create copies of the nodes along the path from `root` to the leaf, replace the value in the new leaf, and leave other branches untouched.

~~~text
do_set(node, shift, i, value):
    new_node = copy(node)

    if shift == 0:
        new_node.values[i AND (B - 1)] = value
    else:
        slot = (i >> shift) AND (B - 1)
        new_node.children[slot] =
            do_set(node.children[slot], shift - bits_per_level, i, value)

    return new_node

set(vector, i, value):
    require 0 <= i < vector.count

    if i >= tail_start(vector):
        new_tail = copy(vector.tail)
        new_tail[i - tail_start(vector)] = value
        return Vector(vector.count, vector.shift, vector.root, new_tail)

    new_root = do_set(vector.root, vector.shift, i, value)
    return Vector(vector.count, vector.shift, new_root, vector.tail)
~~~

This is pseudocode illustrating path copying; real implementations may use array nodes, presence bitmaps, or dedicated optimizations. The key point is that the function never mutates the input node.

### 5.1. Sharing Example After an Update

Suppose a vector has four leaf blocks:

~~~text
V0 root
  |
  +-- A
  +-- B
  +-- C
  +-- D
~~~

We replace an element inside block C. The new version only needs to create copies of the root, the branch leading to C, and leaf C:

~~~text
V0 root                 V1 root'
  |                       |
  +-- A                   +-- A
  +-- B                   +-- B
  +-- C                   +-- C'
  +-- D                   +-- D
~~~

A, B, and D are shared. C' holds the new value; C is still used by V0. Because shared nodes are never modified, both versions yield independent read results.

### 5.2. Update Cost

If the trie has height h, an update in the trie creates about O(h) new nodes and takes O(h) time, i.e., O(log_B n). If replacing only an element in the tail, at most B elements must be copied, so the cost is O(B), treated as O(1) when B is fixed.

There is no full copy of the vector. New memory is proportional to the modified path and the tail region if the operation falls in the tail.

## 6. Appending to the End

The `append` or `conj` operation creates a new vector with the element at the end:

~~~text
append(vector, value):
    if tail has fewer than B values:
        new_tail = copy(tail)
        add value to new_tail
        return Vector(count + 1, shift, root, new_tail)

    new_root, new_shift = push_full_tail_into_trie(root, shift, tail)
    return Vector(count + 1, new_shift, new_root, [value])
~~~

`push_full_tail_into_trie` is the step that inserts the full tail block into the tree. It locates the next block slot, copies the path needing modification, and may create a new root if the current tree has exhausted capacity at its existing height.

### 6.1. When Does the Tree Grow in Height?

One node at each level has up to B branches. When all positions routable by the current root are used, adding a new leaf block requires creating a root one level taller. The new root typically has one branch pointing to the old tree and one branch pointing to the new path.

Height growth does not occur on every append. It only occurs when block count exceeds the current level's capacity, so the higher cost is amortized across many additions.

### 6.2. Is Append Truly O(1)?

Two phrasings must be distinguished:

- **Per-call cost:** most `append` calls only copy a tail of up to B elements, yet calls where the tail is full must copy a path in the trie, taking O(log_B n).
- **Amortized cost:** because a block is pushed into the trie only every B additions and height increases are very rare, average cost over a sequence of appends is O(1) for fixed B.

Therefore, do not claim every `append` has worst-case O(1). The accurate guarantee is amortized O(1); some additions can take O(log_B n).

## 7. Removing the Last Element

The `pop` operation creates a new vector without the last element. If the tail still has more than one element, create a new tail omitting the final value. If the tail has only one element left, the implementation must extract the last leaf block from the trie as the new tail, while creating a new path and potentially shrinking root height if a level is no longer needed.

Because the trie must be updated when the tail empties or is about to empty, some `pop` calls can take O(log_B n). With a standard tail-and-trie design, `pop` cost is usually described as amortized O(1). Check the specific convention for empty vectors and single-element vectors separately.

~~~text
pop(vector):
    require vector.count > 0

    if tail has more than one value:
        return Vector(count - 1, shift, root, tail without last value)

    new_tail = rightmost_leaf_before_tail(root)
    new_root = remove_rightmost_leaf_persistently(root)
    new_root, new_shift = shrink_root_if_possible(new_root, shift)
    return Vector(count - 1, new_shift, new_root, new_tail)
~~~

The pseudocode focuses on the core idea. Real implementations must handle empty final blocks, empty branches, and collapsible roots.

## 8. Complexity and Memory

Let n be the number of elements, B be the fixed branching factor, and `h = O(log_B n)` be the trie height:

| Operation | Typical cost | Explanation |
|---|---:|---|
| `get(i)` | O(log_B n), O(1) if in tail | Traverse levels or read tail |
| `set(i, value)` | O(log_B n) | Copy path to leaf; tail copied with bounded size |
| `append` | Amortized O(1); O(log_B n) on tail push | Add to tail or copy path in trie |
| `pop` | Amortized O(1); O(log_B n) on pulling block from trie | Shrink tail or update trailing path |
| Full vector traversal | O(n) | Read blocks in order |
| Memory of one vector | O(n) | Store values and trie nodes |
| New memory for `set` | O(log_B n) nodes | Create only the affected path |

If retaining u versions and each version performs one `set`, total additional memory is typically `O(u log_B n)` nodes in the model where each update changes one position. If versions append sequentially, tails and pushed paths are also shared; total nodes depend on how many times blocks are pushed into the tree and how many times the root grows in height.

This analysis is at the node-count level, excluding the fixed size of each node and tail region. With `B = 32`, each node can hold up to 32 references or values. A large branching factor makes the tree shallower yet widens each node.

## 9. Comparison with Arrays and Immutable Linked Lists

| Criterion | Mutable array | Immutable linked list | Persistent vector |
|---|---|---|---|
| Indexed access | O(1) | O(n) | O(log_B n), usually very few levels |
| Replace one element | O(1) in place | O(i) if preserving old version | O(log_B n) |
| Prepend | O(n) if shifting elements | O(1) | Not efficient in basic vector trie; usually O(n) or needs another structure |
| Append | Amortized O(1) with dynamic array | O(n) without dedicated tail structure | Amortized O(1) |
| Preserve old versions | Needs copies or logs | Natural via tail sharing | Natural via branch sharing |
| Sequential traversal | Very good locality | Pointer chasing | Block-by-block, better locality than lists |
| Extra memory on update | None if in place; O(n) if snapshot | O(1) prepend; O(i) middle update | O(log_B n) nodes for `set` |

Persistent vectors fit when indexed access and history retention are needed. Immutable lists fit when operations are primarily at the head and tail sharing is needed. Mutable arrays remain best when only one current state is needed, version retention is unnecessary, and fast contiguous access is prioritized.

## 10. How Does the Branching Factor B Affect Things?

Increasing B reduces height because each level routes to more branches:

~~~text
height ≈ log_B(n)
~~~

However, larger nodes require more references or slots. This can increase single-node copy cost, wasted empty slots in nodes, and cache pressure.

| Factor B | Bits per branch | Characteristics |
|---:|---:|---|
| 4 | 2 | Small nodes, deeper tree |
| 16 | 4 | Medium nodes, fewer levels |
| 32 | 5 | Popular choice in persistent vectors |
| 64 | 6 | Wider nodes, tree can be shallower |

There is no optimal B for every environment. Reference size, cache lines, data size, node copy cost, and element count must be considered. An implementation can pick a fixed B suited to its architecture or library.

## 11. Limits of Vector Tries and Variants

### 11.1. Concatenating Two Vectors

Concatenating two vectors is not as simple as appending one element. Simply iterating over the second vector and appending each value takes O(m) time for m elements, plus amortized append costs. That works, yet does not maximally reuse shareable tree blocks.

**Relaxed Radix Balanced Trees (RRB-trees)** are a variant supporting more efficient concatenation, splitting, and slicing of vectors. They allow nodes to store cumulative sizes or branch size tables to handle trees not strictly balanced by fixed bit chunks. Concatenation and split operations can achieve O(log n) or `O(log n + related structural cost)` in a proper RRB design, while still supporting structural sharing.

### 11.2. Batch Updates

If many scattered positions need changing, creating a separate new path for each position can repeat a lot of work. An implementation can batch updates along shared branches or use a temporary builder permitted to mutate unpublished nodes, then freeze it into an immutable vector. Builders reduce node creation during a batch update, provided they never mutate nodes already shared by other versions.

### 11.3. Immutable Structure vs. Mutable Values

A vector trie can be structurally immutable while still holding references to mutable objects. If that object changes, versions sharing the reference will observe the change. If versions must reflect deep snapshots, use immutable values or copy/manage nested data.

## 12. Example Applications

### 12.1. UI State History

An editor stores a list of elements on screen. When the user alters an element at position i, a persistent vector creates a new version by copying the path to that position. Unchanged elements are shared. Undo simply switches back to the previous version's root; redo re-selects the subsequent version's root.

### 12.2. Versioned Configuration Snapshots

A service holds a vector of processing rules ordered by priority. When modifying a rule, the system creates a new vector and continues serving read tasks using the old version. Tasks starting after the new version is published can use the new root.

### 12.3. Point-in-Time Analytics Data

A system stores a vector of daily values. Each new day is appended; when correcting an existing day, the system creates a new version via path copying. Old reports can still read their corresponding snapshot without copying the entire data series.

### 12.4. Stacks and Queues

Persistent vectors can back stacks or queues when indexed access or version retention is needed. However, if only head push/pop is required, an immutable linked list is simpler and more economical. If FIFO with two-ended operations is needed, a persistent queue based on two lists or a finger tree can be used depending on requirements.

## 13. Invariants and Common Implementation Mistakes

### Mutating Published Nodes

When a trie node is referenced by multiple versions, never mutate its child array or inner values. Updates must copy the node before modifying. A mutable builder can be used for newly created unshared nodes, yet once a version is published, nodes must become immutable.

### Computing Branches Incorrectly from Bit Chunks

Wrong shifts, masks, or offsets can cause two distinct indices to access the same slot or read the wrong block. Use the exact same bit-chunking rules for `get`, `set`, `append`, and `pop`.

### Confusing Size with Capacity

The trie may have allocated slots that do not yet hold valid elements. `count` is the source of truth determining which indices are valid to read. Never treat every physical slot existing in a node as a vector element.

### Handling the Tail Inconsistently

When the tail is full, the exact old tail block must be pushed into the trie and a new tail created. If `tail_start` is miscalculated, an element may appear twice or go missing between the tail and the trie.

### Not Growing or Shrinking Height at the Right Time

When the trie exceeds capacity, a new root must be created; when `pop` leaves the root with a single unnecessary branch, height can be collapsed. Forgetting these steps can corrupt routing paths or bloat tree height needlessly.

### Using Vectors for Unsuitable Operations

Persistent vectors optimize indexed access, point updates, and tail appends. If the application frequently inserts in the middle or concatenates large vectors, consider RRB-trees, ropes, or another structure with efficient matching operations.

## 14. Process for Choosing a Structure

Before using a persistent vector, determine:

1. Do old versions need to be retained, or is only the current state needed?
2. What is the frequency of indexed access compared to prepending or appending?
3. Do updates usually change one position or multiple regions?
4. Is frequent concatenation, splitting, or slicing required?
5. What vector sizes and concurrent version counts might be reached?
6. Are values stored in the vector deeply immutable, or references to mutable objects?

If indexed access, tail appending, and multiple versions are needed, a persistent vector is a balanced choice. If only prepending/popping at the head is needed, a persistent linked list is usually simpler. If frequent concatenation and splitting are needed, consider RRB-trees or finger trees. If history is unnecessary, a mutable dynamic array can offer better access speed and locality.

## 15. Key Takeaways

A vector trie is a branching tree that uses bit chunks of an index to route to elements. Persistent vectors typically combine a trie with a tail holding up to B trailing elements. `get` and `set` take O(log_B n) steps in general; `set` copies only the path to the leaf and shares unchanged branches. `append` and `pop` usually have amortized O(1) cost due to the tail, though some calls must push or pull blocks from the trie and cost O(log_B n).

Persistent vectors fit sequences requiring indexed access and multiple retained versions. Preserve node immutability, use consistent bit chunks, distinguish logical size from physical capacity, and manage the tail accurately. When efficient vector concatenation or splitting is needed, consider variants like RRB-trees instead of assuming basic vector tries optimize every operation.

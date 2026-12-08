# LOUDS Level-Order Tree Representation at the Conceptual Level

In the **Compact Representations** chapter of the COMPUTER_SCIENCE_DATA_STRUCTURES module, we examine how to store tree structures so that parent–child relationship metadata occupies minimal memory. This module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to analyze invariants, operations, and time/space complexity to choose suitable structures. LOUDS stands for *Level-Order Unary Degree Sequence* — a sequence of node degrees in unary code, ordered by level order.

## 1. The Problem LOUDS Solves

A tree can be stored using linked node objects. Each node holds a value and one or more pointers to child nodes; sometimes there is also a pointer to the parent node. This is intuitive and convenient when adding, deleting, or moving branches. However, each pointer consumes memory, nodes may be scattered across memory, and allocating many small objects adds management overhead.

If the tree has already been built and is primarily read, we may want to store its structure in a more compact, contiguous sequence. **LOUDS** stands for *Level-Order Unary Degree Sequence* — a sequence of node degrees in unary encoding, arranged in level-order traversal.

Core idea:

1. Number the nodes in breadth-first search (BFS) order, starting from the root.
2. For each node in that order, write its child count as a unary bit sequence.
3. Concatenate the bit sequences into a single bit vector.

LOUDS describes a rooted tree with ordered children. It preserves which node is the parent of which and the order among children, but it does not by itself store node values or labels. Values are typically placed in a separate array in the same BFS order.

## 2. Encoding Convention Used in This Lesson

Several LOUDS variants differ in leading-bit conventions or dummy nodes. To keep examples and formulas consistent, this lesson uses the following simple convention:

- The tree has exactly one root node; no dummy node is added.
- Nodes are numbered starting from **1**, with the root as node 1.
- Node order is BFS: process the root first, then each level from left to right.
- For a node of degree d, i.e., having d children, write d `1` bits followed by one `0` bit: d ones followed by 0.
- Concatenate blocks in BFS order of the nodes.

A `1` bit represents an edge leading to a child node; a `0` bit terminates a node's description. Because a tree with n nodes has exactly n−1 edges, the bit vector has:

- n−1 `1` bits, each corresponding to an edge;
- n `0` bits, each terminating a node;
- 2n−1 bits in total.

This is the size of the structural tree encoding, excluding the value array, edge labels, and auxiliary structures for fast queries.

## 3. Step-by-Step Encoding Example

Consider an ordered tree as follows:

~~~text
             R
           /   \
          A     B
         / \     \
        C   D     E
~~~

Level-order traversal yields the node numbering:

~~~text
1:R, 2:A, 3:B, 4:C, 5:D, 6:E
~~~

Degree of each node in this order:

| Node # | Node | Children | LOUDS Block |
|---:|:---:|---:|:---:|
| 1 | R | 2 | 110 |
| 2 | A | 2 | 110 |
| 3 | B | 1 | 10 |
| 4 | C | 0 | 0 |
| 5 | D | 0 | 0 |
| 6 | E | 0 | 0 |

Concatenating blocks in the order above:

~~~text
LOUDS = 110 | 110 | 10 | 0 | 0 | 0
      = 11011010000
~~~

We have 5 `1` bits because the tree has 5 edges, and 6 `0` bits because the tree has 6 nodes. Total: 11 bits, which equals 2×6−1.

### Reading Back the Bit String

Each `0` bit ends a node's block. Therefore, we can scan the sequence from left to right and partition it into blocks:

~~~text
11 0 | 11 0 | 1 0 | 0 | 0 | 0
  R  |  A  |  B  | C | D | E
~~~

The first block indicates root R has two children. The first two `1` bits correspond to the two edges to A and B. The second block indicates A has two children C and D. The third block indicates B has one child E. The last three blocks contain only a `0` bit, so C, D, and E are leaf nodes.

The key observation is that `1` bits are read in global order. The 1st `1` bit points to node 2, the 2nd `1` bit points to node 3, the 3rd `1` bit points to node 4, and so on. In other words, the k-th `1` bit represents the child node numbered k+1.

## 4. From Bit Vector to Tree Operations

To understand the operations, distinguish two operations on a bit vector:

- rank_b(B, p): the number of `b` bits in B from the beginning up to and including position p.
- select_b(B, k): the position of the k-th occurrence of bit `b`, counting from 1.

Let B be a LOUDS bit vector under the convention in Section 2. Define:

zᵢ = select₀(B, i), with z₀ = 0.

Thus, zᵢ is the position of the `0` bit terminating the block of the i-th node.

### Finding the Number of Children of a Node

The number of `1` bits in node i's block is the child count of that node:

degree(i) = rank₁(B, zᵢ) − rank₁(B, zᵢ₋₁)

In the example, node A's block (node 2) lies between the 1st `0` bit and the 2nd `0` bit. By the end of the first block there are 2 `1` bits; by the end of the second block there are 4 `1` bits. Hence A has 4−2=2 children.

### Finding the Range of Child Numbers

Because `1` bits correspond sequentially to nodes 2, 3, 4, ..., the children of a node always form a contiguous range in BFS order.

If node i has at least one child, the first and last child numbers are:

- firstChild(i) = rank₁(B, zᵢ₋₁) + 2
- lastChild(i) = rank₁(B, zᵢ) + 1

For node A, the two values are 2+2=4 and 4+1=5. Thus A's children are nodes 4 and 5, i.e., C and D. If the degree is 0, the node has no child range; do not apply the first-child or last-child formulas.

### Finding the Parent of a Node

Every node except the root corresponds to a `1` bit. Node j corresponds to the (j−1)-th `1` bit. That `1` bit lies inside the parent node's block. The number of `0` bits preceding it tells how many blocks have already ended; the next block is the parent's block:

parent(j) = rank₀(B, select₁(B, j−1)) + 1, for j > 1.

For instance, node E has number 6 and therefore corresponds to the 5th `1` bit. This bit lies in the third block; there are two `0` bits before it, so the parent of node 6 is node 2+1=3, i.e., B.

These formulas use the bit indexing and rank/select conventions defined here. If a LOUDS library uses 0-based indexing or adds a leading bit, adjust the index offsets accordingly.

## 5. Building LOUDS via BFS

LOUDS can be built directly using a queue. When popping a node from the queue, emit a `1` bit for each child and push the children to the back of the queue in order; then emit a `0` bit to terminate the current node's block.

Pseudocode:

~~~text
queue = [root]
B = empty bitvector
node_values = empty array

while queue is not empty:
    v = queue.pop_front()
    node_values.append(v.value)

    for child in v.children_in_order:
        B.append(1)
        queue.push_back(child)

    B.append(0)
~~~

The loop processes nodes in BFS order because the queue is FIFO. Children are added in order, so sibling order is preserved. The `node_values` array stores payloads in exact LOUDS node order: the first element is the root, the next is node 2, and so on.

For n nodes, each node is dequeued once and each edge is processed once. Thus, construction time is O(n), and the structural bit vector has 2n−1 bits. If the tree is already stored in a BFS array, we can also build the blocks by reading the degree of each node sequentially.

## 6. Memory and Query Complexity

The bit vector itself requires 2n−1 bits. If bits are tightly packed in memory, this structural portion is roughly n/4 bytes when n is large enough. That figure excludes:

- the array of values or labels for the n nodes;
- labels for the n−1 edges if the problem requires them;
- auxiliary indices for rank/select;
- padding, memory alignment, and overhead of the specific storage structure.

For fast queries, practical implementations usually build rank/select indices over the bit vector. With suitable auxiliary structures, rank and select can be supported in constant time while adding only a small memory overhead compared to the bit vector. Scanning the raw bit string without indices may traverse many bits per query and no longer guarantees constant time.

| Operation | Typical Cost with rank/select |
|---|---:|
| Build encoding from tree | O(n) |
| Find degree of a node | O(1) |
| Find parent of a non-root node | O(1) |
| Find child range of a node | O(1) |
| List all k children | O(k) |
| Traverse entire tree | O(n) |

This table assumes the bit vector has rank/select indices and accessing the value array is O(1). It describes structural query costs; processing payloads may incur additional time depending on data type.

## 7. When Is LOUDS Appropriate?

LOUDS is useful when the tree is relatively stable and the application needs to store or read the tree structure with low memory usage. Common scenarios include:

- **Dictionary tries or string indices:** store branch structure level by level; edge labels and end-of-word flags are stored in auxiliary arrays.
- **Static indices:** the tree is built upfront and serves many read queries.
- **Large hierarchical datasets:** need to serialize structure and reload it in a consistent order.
- **Cache-conscious systems:** bits and payloads placed in contiguous arrays can exploit memory locality better than many separately allocated node objects.

LOUDS is less convenient when the structure changes frequently. Inserting or deleting a node can shift part of the bit vector and force auxiliary indices to be updated. Dynamic bit vector structures supporting updates exist, but they are more complex and can increase memory or time costs.

LOUDS is also not a drop-in replacement for every data structure:

- It describes a **rooted tree**, and does not directly represent general graphs with cycles or nodes with multiple parents.
- It preserves child order, but if representing a binary tree where a node has only one child, a single-element order does not tell whether it is a left child or right child. Position metadata or a dedicated encoding convention is needed.
- It does not store node values, edge labels, or string contents itself. Those must be stored separately and aligned with BFS order.
- Operations based on depth-first traversal or extracting a subtree are not necessarily as straightforward as with pointer-based representations; auxiliary structures and actual query patterns must be considered.

## 8. Choosing Between LOUDS and Other Tree Representations

| Primary Need | Usually Suitable Representation |
|---|---|
| Frequent add, delete, splice operations | Linked nodes with child lists or dynamic child arrays |
| Indexing nodes and level-order traversal | BFS node array or list |
| Static tree storage with compact structure | LOUDS with rank/select index |
| Binary tree requiring clear left/right distinction | Binary representation with explicit child slots |
| Many-to-many relationships, cycles | Adjacency list or appropriate graph structure |

When choosing, start from the operations your program performs most often. If continuous updates are needed, the simplicity of pointer or child-list representations is usually worth more than saving bits. If the tree is nearly immutable, node count is large, and read queries dominate, LOUDS can substantially reduce memory spent on parent–child links.

## 9. Self-Check Questions

Using the example tree above, try answering:

1. Why does the LOUDS string have 6 `0` bits and 5 `1` bits?
2. What does the third block `10` tell us about node B?
3. Which node does the fifth `1` bit represent, and which node does the block containing that bit identify as its parent?
4. If we store only the bit vector and discard the payload array, can we recover the values R, A, B, C, D, E?
5. If the tree requires continuous branch insertions and deletions, what makes LOUDS less convenient than a linked-node representation?

A good answer clearly distinguishes **tree structure** from **node-attached data**, and states the condition under which rank/select queries achieve constant time. That is the basis for evaluating LOUDS as a compact representation choice in data structure design.

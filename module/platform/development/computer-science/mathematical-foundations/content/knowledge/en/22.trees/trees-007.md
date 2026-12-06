# Binary trees, m-ary trees, and node-count bounds

A tree is a data structure and mathematical model used to represent hierarchical relationships. A directory with subdirectories, an expression with operands and sub-operations, or a decision with multiple branches can all be modeled by a tree. When analyzing trees, we often need to know at most how many nodes a tree can contain at a given depth, how the total number of nodes is bounded in terms of height, or how the number of leaves relates to the number of internal nodes.

A **binary tree** restricts each node to at most two children; an **\(m\)-ary tree** restricts each node to at most \(m\) children. These restrictions allow deriving bounds on node counts and height. They also explain why balanced trees typically give logarithmic-time search operations, whereas skewed trees can cause operations to grow linearly.

## 1. Rooted trees and basic terminology

In this lesson, we consider finite, non-empty, rooted trees. A rooted tree is a connected undirected graph with no cycles, in which one vertex is chosen as the **root**. From the root, we orient hierarchical relations to define parents and children.

Terminology:

- **Node**: a vertex of the tree.
- **Root**: the starting node, with no parent.
- **Parent**: the node immediately above another node.
- **Child**: a node immediately below its parent.
- **Siblings**: nodes with the same parent.
- **Ancestors**: nodes lying on the path from the root to a node.
- **Descendants**: nodes lying below a node.
- **Internal node**: a node with at least one child.
- **Leaf node**: a node with no children.

A node may have 0, 1, or more children depending on the tree type. Every non-root node has a unique parent.

### 1.1. Level, depth, and height

We use the convention:

- The root is at level 0.
- The depth of a node is the number of edges on the path from the root to that node.
- The height of the tree \(h\) is the maximum depth of a node, that is, the number of edges on the longest path from the root to a leaf.

Under this convention, a tree consisting of only the root has height 0. A path consisting of \(h+1\) nodes has height \(h\).

Some texts number levels starting from 1 or define height by the number of nodes on the path. When using formulas, one must identify the convention first. The formulas in this lesson use the root at level 0 and height measured in edges.

## 2. Binary trees

A **binary tree** is a rooted tree in which each node has at most two children. Two child positions are distinguished:

- Left child.
- Right child.

A node may have only a left child, only a right child, both, or no children.

Example:

~~~text
          A
         / \
        B   C
       /     \
      D       E
~~~

In this tree:

- \(A\) is the root.
- \(B,C\) are children of \(A\).
- \(D\) is the left child of \(B\).
- \(E\) is the right child of \(C\).
- \(D,E\) are leaves; \(A,B,C\) are internal nodes.
- The height of the tree is 2.

### 2.1. Left and right positions are meaningful

In an ordered binary tree, a tree with left child \(B\) and right child \(C\) differs from a tree with left child \(C\) and right child \(B\), even though the undirected structure may look the same. This distinction is important in expression trees and binary search trees.

### 2.2. Strict (full) binary trees

A **strict binary tree** (sometimes called a full binary tree) is a tree in which every internal node has exactly two children. Every node therefore has 0 or 2 children.

Example:

~~~text
          A
         / \
        B   C
       / \
      D   E
~~~

Nodes \(A\) and \(B\) have exactly two children; \(C,D,E\) are leaves.

### 2.3. Perfect binary trees

A **perfect binary tree** is a tree in which:

1. Every internal node has exactly two children.
2. All leaves lie at the same level.

Example of a perfect tree of height 2:

~~~text
              A
           /     \
          B       C
         / \     / \
        D   E   F   G
~~~

Every level from 0 to 2 is completely filled.

### 2.4. Complete binary trees

A **complete binary tree** is usually defined as a tree in which every level, except possibly the last level, is completely filled; the nodes on the last level are filled from left to right without gaps in between.

Example:

~~~text
              A
           /     \
          B       C
         / \     /
        D   E   F
~~~

This tree is complete but not perfect because the last level has only three nodes. A perfect tree is always complete, whereas a complete tree is not necessarily perfect.

The terms "full", "complete", and "perfect" are sometimes translated inconsistently in literature. Therefore, when proving or implementing, state the specific structural condition rather than relying solely on the name.

## 3. \(m\)-ary trees

For an integer \(m\ge2\), an **\(m\)-ary tree** is a rooted tree in which each node has at most \(m\) children.

The child positions can be numbered from 1 to \(m\). If the order of the positions is distinguished, the tree is an ordered \(m\)-ary tree.

- A binary tree is the case \(m=2\).
- A ternary tree is the case \(m=3\).
- A quaternary tree is the case \(m=4\).

Example of a ternary tree:

~~~text
             A
          /  |  \
         B   C   D
        / \      |
       E   F     G
~~~

Each node has no more than three children. Node \(A\) has three children; \(B\) has two children; \(D\) has one child.

### 3.1. Full \(m\)-ary trees

A **full \(m\)-ary tree** is a tree in which every internal node has exactly \(m\) children. Leaf nodes have 0 children. Thus, the number of children of each node can only be 0 or \(m\).

For \(m=2\), this is precisely a strict binary tree.

### 3.2. Perfect \(m\)-ary trees

A perfect \(m\)-ary tree has every internal node with exactly \(m\) children and all leaves at the same level. Then all levels from 0 to height \(h\) are completely filled.

We can distinguish:

- \(m\)-ary tree: each node has at most \(m\) children.
- Full \(m\)-ary tree: each internal node has exactly \(m\) children.
- Perfect \(m\)-ary tree: a full tree with all leaves at the same depth.

## 4. Bounds on the number of nodes at each level

Consider an \(m\)-ary tree with the root at level 0. Let \(N_i\) be the number of nodes at level \(i\).

At level 0 there is only the root:

\[
N_0=1.
\]

Each node has at most \(m\) children. Therefore:

\[
N_1\le m,\qquad
N_2\le m^2,\qquad
\ldots
\]

In general:

\[
\boxed{N_i\le m^i}.
\]

Proof by induction:

- Base case \(i=0\): \(N_0=1=m^0\).
- Inductive step: if \(N_i\le m^i\), each node at level \(i\) has at most \(m\) children, so \(N_{i+1}\le mN_i\le m^{i+1}\).

For binary trees, this bound becomes:

\[
\boxed{N_i\le2^i}.
\]

## 5. Bounds on the total number of nodes in terms of height

If an \(m\)-ary tree has height \(h\), the levels are indexed \(0,1,\ldots,h\). The total number of nodes is:

\[
N=\sum_{i=0}^{h}N_i.
\]

Using the bound \(N_i\le m^i\):

\[
N\le1+m+m^2+\cdots+m^h.
\]

This is a finite geometric series. For \(m\ne1\):

\[
\boxed{
N\le\frac{m^{h+1}-1}{m-1}.
}
\]

This is the maximum number of nodes in an \(m\)-ary tree of height \(h\). Equality holds when every level from 0 to \(h\) has all \(m^i\) nodes, that is, a perfect tree.

### 5.1. Binary tree case

Substituting \(m=2\):

\[
\boxed{N\le2^{h+1}-1}.
\]

Examples:

| Height \(h\) | Maximum number of nodes \(2^{h+1}-1\) |
|---:|---:|
| 0 | 1 |
| 1 | 3 |
| 2 | 7 |
| 3 | 15 |
| 4 | 31 |
| 5 | 63 |

A binary tree of height 3 has at most 15 nodes.

### 5.2. Ternary tree case

For \(m=3\):

\[
N\le1+3+9+\cdots+3^h
=\frac{3^{h+1}-1}{2}.
\]

If \(h=2\), the maximum number of nodes is:

\[
1+3+9=13.
\]

## 6. Lower bound on node count in terms of height

A tree of height \(h\) must have at least one path from the root to a leaf consisting of \(h\) edges. That path contains \(h+1\) distinct nodes. Therefore:

\[
\boxed{N\ge h+1}.
\]

Equality holds when the tree is simply a path of \(h+1\) nodes, meaning every non-leaf node has only one child on that path.

Hence, for an \(m\)-ary tree of height \(h\):

\[
\boxed{
h+1\le N\le\frac{m^{h+1}-1}{m-1}.
}
\]

For a binary tree:

\[
h+1\le N\le2^{h+1}-1.
\]

Height gives the length of the longest path; the number of nodes can vary greatly between a path-shaped tree and a full tree.

## 7. Bounds on height in terms of node count

From the upper bound:

\[
N\le\frac{m^{h+1}-1}{m-1}.
\]

Multiply both sides by \(m-1\) and rearrange:

\[
(m-1)N+1\le m^{h+1}.
\]

Take the base-\(m\) logarithm:

\[
\log_m((m-1)N+1)\le h+1.
\]

Since \(h\) is an integer:

\[
\boxed{
h\ge
\left\lceil\log_m((m-1)N+1)\right\rceil-1.
}
\]

This is the lower bound on height for a tree with \(N\) nodes where each node has at most \(m\) children. The bound is achieved by a tree filled level by level from top to bottom; on the last level, positions are filled consecutively.

For a binary tree:

\[
\boxed{h\ge\lceil\log_2(N+1)\rceil-1}.
\]

On the other hand, the maximum height of a tree with \(N\) nodes is:

\[
\boxed{h\le N-1},
\]

because the longest path cannot contain more than \(N\) distinct nodes.

### 7.1. Examples

A binary tree has \(N=15\) nodes. Lower bound on height:

\[
h\ge\lceil\log_2(16)\rceil-1=4-1=3.
\]

A perfect tree of height 3 has exactly 15 nodes, so the bound is achieved.

If \(N=10\):

\[
h\ge\lceil\log_2(11)\rceil-1=4-1=3.
\]

A binary tree with 10 nodes cannot have height less than 3. However, the tree can still be taller if the nodes are skewed to one side.

## 8. Number of leaves in a full \(m\)-ary tree

Let:

- \(I\): the number of internal nodes.
- \(L\): the number of leaf nodes.
- \(N=I+L\): the total number of nodes.

In a full \(m\)-ary tree, every internal node has exactly \(m\) children. The total number of edges equals the total number of children counted from internal nodes:

\[
|E|=mI.
\]

On the other hand, a tree with \(N\) nodes always has \(N-1\) edges. Therefore:

\[
mI=N-1=I+L-1.
\]

It follows that:

\[
(m-1)I=L-1.
\]

Hence:

\[
\boxed{L=(m-1)I+1}.
\]

Since \(N=I+L\), we also have:

\[
\boxed{N=mI+1}.
\]

### 8.1. Full binary tree case

With \(m=2\):

\[
\boxed{L=I+1},\qquad
\boxed{N=2I+1}.
\]

For example, a full binary tree with 6 internal nodes will have:

\[
L=6+1=7
\]

leaf nodes and a total of:

\[
N=6+7=13
\]

nodes.

### 8.2. Full ternary tree example

If a full ternary tree has \(I=4\) internal nodes:

\[
L=(3-1)\cdot4+1=9,
\]

\[
N=4+9=13.
\]

The result also agrees with the formula \(N=3I+1=13\).

### 8.3. Bound when the tree is not full

For an arbitrary \(m\)-ary tree, each internal node has at least one and at most \(m\) children. The total number of edges satisfies:

\[
I+L-1\le mI.
\]

Therefore:

\[
\boxed{L\le(m-1)I+1}.
\]

Equality holds only when every internal node has all \(m\) children, that is, the tree is full. One must not use the equality \(L=(m-1)I+1\) for an arbitrary \(m\)-ary tree without knowing it is full.

## 9. Number of nodes of a perfect \(m\)-ary tree

In a perfect \(m\)-ary tree of height \(h\), each level \(i\) has exactly \(m^i\) nodes. Therefore:

\[
N=1+m+m^2+\cdots+m^h
=\boxed{\frac{m^{h+1}-1}{m-1}}.
\]

The number of leaves is the number of nodes at the last level:

\[
\boxed{L=m^h}.
\]

The number of internal nodes is:

\[
I=1+m+\cdots+m^{h-1}
=\frac{m^h-1}{m-1}.
\]

Substituting into the full-tree formula:

\[
(m-1)I+1
=(m-1)\frac{m^h-1}{m-1}+1
=m^h=L.
\]

Thus, the formulas for levels, total node count, and leaf count are completely consistent.

## 10. Array representation of a binary tree

For a complete binary tree, nodes can be stored in level order in an array. Using 0-based indexing:

- A node at index \(i\) has its left child at index \(2i+1\).
- Its right child is at index \(2i+2\).
- The parent of a node at index \(i>0\) is \(\lfloor(i-1)/2\rfloor\).

Array example:

~~~text
Index:  0  1  2  3  4  5
Value:  A  B  C  D  E  F
~~~

Corresponding tree:

~~~text
          A
        /   \
       B     C
      / \   /
     D   E F
~~~

With 1-based indexing, the formulas change to left child \(2i\), right child \(2i+1\), and parent \(\lfloor i/2\rfloor\). Do not mix the two indexing conventions.

Array representation is particularly efficient for complete trees because positions are filled nearly contiguously. For sparse or skewed trees, an array can waste many slots; in those cases, node-and-pointer structures are usually more suitable.

## 11. Height and algorithm complexity

Many tree operations depend on height \(h\):

- Going from the root to a leaf takes at most \(O(h)\) steps.
- Searching in a binary search tree takes \(O(h)\) time.
- Insertion or deletion in a binary search tree also typically depends on \(h\), excluding rebalancing costs.
- Traversing the entire tree requires \(O(N)\) time because each node is visited a constant number of times.

If a binary tree is well-balanced, its height is typically \(O(\log N)\). Then search, insertion, or deletion can achieve \(O(\log N)\) in suitable balanced structures.

If a tree is skewed into a path, its height is \(N-1\), so path-dependent operations can take \(O(N)\).

For a balanced \(m\)-ary tree, the number of nodes grows exponentially with height, so height grows logarithmically in base \(m\) with respect to the number of nodes. However, knowing only that each node has at most \(m\) children does not guarantee that the tree is balanced.

## 12. Comprehensive examples

### Example 1: Maximum node count bound

A binary tree has height \(h=4\). Maximum number of nodes:

\[
N_{\max}=2^{4+1}-1=31.
\]

Maximum number of nodes at level 4:

\[
2^4=16.
\]

### Example 2: Height bound

A ternary tree has \(N=40\) nodes. We have:

\[
h\ge
\left\lceil\log_3((3-1)\cdot40+1)\right\rceil-1
=\lceil\log_3 81\rceil-1
=4-1=3.
\]

Thus the height is at least 3. A perfect ternary tree of height 3 has at most:

\[
1+3+9+27=40
\]

nodes, so in this case the bound is achieved.

### Example 3: Leaf count of a full tree

A full binary tree has 12 internal nodes. Number of leaves:

\[
L=I+1=13.
\]

Total number of nodes:

\[
N=I+L=25.
\]

### Example 4: Distinguishing full and perfect trees

A binary tree has every internal node with exactly two children, yet leaves lie at depths 2 and 3. That tree is a full binary tree, but not perfect. The formula \(L=I+1\) still holds, whereas the node-count formula in terms of height \(2^{h+1}-1\) is only an upper bound and does not necessarily achieve equality.

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Indexing the root at level 1 and using level-0 formulas | All exponents are shifted by one unit | State clearly whether the root is at level 0 or 1 |
| Assuming a binary tree must have exactly two children at every node | The definition of a binary tree only requires at most two children | Distinguish general binary trees from full binary trees |
| Confusing full trees with perfect trees | A full tree does not require all leaves to be at the same level | Check child count and leaf depth separately |
| Using \(2^{h+1}-1\) as the exact node count for every binary tree | This is only an upper bound | Use \(\le\), and use equality only when the tree is perfect |
| Using \(L=I+1\) for every binary tree | This formula requires a full binary tree | Check that every internal node has exactly two children |
| Confusing height with the number of nodes on a path | This lesson measures height in edges | A path has \(h+1\) nodes |
| Assuming bounding the number of children guarantees a balanced tree | The tree can still skew into a path | Additional balancing conditions or algorithms are required |
| Using the \(m\)-ary formula when \(m=1\) | The geometric series formula has denominator \(m-1=0\) | Handle a 1-ary tree separately, which is a path |
| Using complete-tree array formulas for an arbitrary tree | Many empty positions can occur | Choose a pointer representation or suitable structure |

## 14. Self-check exercises

**Question 1.** Define a binary tree. How many children can a node have?

**Question 2.** A binary tree has height 5. Compute the maximum number of nodes at level 5 and the maximum total number of nodes.

**Question 3.** A 4-ary tree has height 2. Compute the upper bound on the number of nodes.

**Question 4.** A binary tree has 20 nodes. Use the logarithmic bound to find the minimum possible height.

**Question 5.** A full ternary tree has 7 internal nodes. Compute the number of leaves and the total number of nodes.

**Question 6.** A full binary tree has 9 leaves. Compute the number of internal nodes and the total number of nodes.

**Question 7.** Explain why a perfect binary tree of height \(h\) has \(2^h\) leaves.

**Question 8.** Why can searching in an unbalanced binary tree take \(O(N)\) time?

### Suggested answers

1. Each node has at most two children, distinguished as left child and right child; a node can have 0, 1, or 2 children.
2. Level 5 has at most \(2^5=32\) nodes; the maximum total number of nodes is \(2^6-1=63\).
3. \(N\le1+4+16=21\), which also equals \((4^3-1)/(4-1)=21\).
4. \(h\ge\lceil\log_2(21)\rceil-1=5-1=4\). A complete tree can achieve height 4.
5. \(L=(3-1)\cdot7+1=15\); \(N=7+15=22\).
6. \(I=L-1=8\); \(N=I+L=17\).
7. The last level is level \(h\); every node at earlier levels has exactly two children, so the number of nodes at level \(h\) is \(2^h\); all nodes at that level are leaves.
8. The tree can skew into a path of length nearly \(N\), so search operations may have to visit nearly every node.

## Conclusion

A binary tree has at most two children per node; an \(m\)-ary tree has at most \(m\) children. With the root at level 0 and height measured in edges, the number of nodes at level \(i\) does not exceed \(m^i\), the total number of nodes does not exceed \((m^{h+1}-1)/(m-1)\), and a tree of height \(h\) must have at least \(h+1\) nodes. In a full \(m\)-ary tree, the number of leaves and the number of internal nodes satisfy \(L=(m-1)I+1\); in a perfect tree, every level achieves the maximum bound. These bounds form the foundation for analyzing height, memory, and operation time on trees in computer science.

# Counting trees and combinatorial problems on trees

A tree can have many shapes, yet its structure is tightly constrained by connectivity and acyclicity. With n vertices, a tree always has exactly `n−1` edges. This property helps us count trees, deduce edge counts, and check whether a structure can be a tree.

When vertices are labeled, counting questions become more interesting: how many different trees exist on the same set of n labels? Cayley's theorem answers with the formula `n^(n−2)`. Prüfer codes explain that formula by establishing a bijection between labeled trees and sequences of length `n−2`. For ordered trees or binary trees, Catalan numbers appear again. If one needs to count spanning trees of an arbitrary graph, the Matrix-Tree theorem provides a way to compute it via a determinant.

This lesson belongs to the **Trees** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The content connects structural properties of trees with combinatorial counting methods, tree encodings, Catalan sequences, and applications in networks, data structures, and algorithms.

After this lesson, you can:

- Use basic properties of trees to deduce edge counts and leaf counts.
- Distinguish labeled trees, rooted trees, ordered trees, and binary trees.
- State and apply Cayley's theorem to count labeled trees.
- Encode and decode trees using Prüfer sequences.
- Count trees with a given degree sequence using the number of occurrences in a Prüfer code.
- Use Catalan numbers to count ordered trees or binary tree shapes according to the exact convention.
- Apply the Matrix-Tree theorem to count spanning trees of a small graph.

## 1. Trees and properties used in counting problems

A **tree** is an undirected graph that is connected and has no cycles. If a tree has n vertices and m edges, then:

\[
\boxed{m=n-1.}
\]

This is one of the most important characterizations of finite trees.

Some commonly used equivalent properties:

- Between any two vertices of a tree there is a unique simple path.
- Removing any edge of a tree causes the graph to lose connectivity.
- Adding an edge connecting two vertices already belonging to the same tree creates a unique cycle.
- If a graph has n vertices, is connected, and has `n−1` edges, then it is a tree.
- If a graph has n vertices, has no cycles, and has `n−1` edges, then it is a tree.

### Proving the number of edges equals n−1

We can prove this by induction on the number of vertices.

- Base case: a tree with one vertex has only 0 edges, which equals `1−1`.
- Inductive step: a tree with at least two vertices always has at least one leaf. Deleting a leaf along with the unique edge incident to it leaves a tree. By the inductive hypothesis, the remaining tree has `n−2` edges. Restoring the deleted leaf and edge, the original tree has `n−1` edges.

### Leaves and leaf count

A leaf is a vertex of degree 1. Every finite tree with at least two vertices has at least two leaves. This can be seen by choosing a longest simple path: both endpoints of the path must be leaves, otherwise the path could be extended.

These properties help reduce tree counting problems to smaller structures by deleting leaves, and also form the foundation of Prüfer codes.

## 2. Distinguishing types of trees when counting

Before using a formula, one must determine what is considered two different trees.

| Tree type | Information considered part of the structure | When are two trees considered different? |
|---|---|---|
| Unlabeled tree | Only connection shape | Different structural type, independent of vertex names |
| Labeled tree | Each vertex carries a distinct label | Simply differing in how labels are connected |
| Rooted tree | One vertex is marked as the root | Different root label or different rooted structure |
| Ordered (plane/ordered) tree | Subtrees of each vertex have a left-to-right order | Changing the order of subtrees can create a new tree |
| Binary tree | Each node has left child and right child positions | Swapping left/right subtrees can create a new tree |

For example, a tree with three child branches attached to the root can have `3!` different orderings if the order of branches is considered meaningful. If order is ignored, those listings of branches are just the same tree.

Cayley's formula, Catalan numbers, and the Matrix-Tree theorem count different objects. One should not choose a formula based solely on the word "tree"; determine whether labels, roots, and order are distinguished.

## 3. Cayley's theorem: counting labeled trees

Given a set of n distinct labels `{1,2,...,n}`. **Cayley's theorem** states that the number of labeled undirected trees on this vertex set is:

\[
\boxed{n^{n-2}\quad(n\ge2).}
\]

Examples:

| Number of vertices n | Number of labeled trees `n^(n−2)` |
|---:|---:|
| 2 | 1 |
| 3 | 3 |
| 4 | 16 |
| 5 | 125 |
| 6 | 1.296 |

For n=1, there is exactly one tree consisting of one vertex and no edges; this case is stated separately because the expression `1^(−1)` is not the standard way to write Cayley's formula.

### Example with three vertices

On labels `{1,2,3}`, a tree must have two edges. There are three possibilities:

- `{12,13}`: vertex 1 connects to 2 and 3.
- `{12,23}`: vertex 2 connects to 1 and 3.
- `{13,23}`: vertex 3 connects to 1 and 2.

Therefore there are 3 trees, matching `3^(3−2)=3`.

### Spanning trees of the complete graph

The complete graph `Kₙ` has every pair of distinct vertices connected by an edge. Every labeled tree on n vertices is a spanning tree of `Kₙ`, and vice versa. Therefore, the number of spanning trees of the complete graph is:

\[
\tau(K_n)=n^{n-2}.
\]

For instance, `K₄` has 16 different spanning trees.

## 4. Prüfer codes: representing a tree as a sequence

A Prüfer code is a way to encode a labeled tree as a sequence of numbers. For a tree with n vertices labeled `{1,...,n}`, the Prüfer code has length `n−2` and each element belongs to the label set.

### How to encode a tree into a Prüfer sequence

Repeat until only two vertices remain:

1. Find the leaf with the smallest label in the current tree.
2. Record the label of the vertex adjacent to that leaf into the sequence.
3. Delete the leaf along with the edge incident to it.

After `n−2` deletions, the resulting sequence is the Prüfer code of the tree.

For example, consider the tree with edges:

\[
\{12,13,14,35\}.
\]

The degrees are `deg(1)=3`, `deg(2)=1`, `deg(3)=2`, `deg(4)=1`, `deg(5)=1`.

- The smallest leaf is 2; record neighbor 1, then delete 2.
- The remaining leaves are 4 and 5; the smallest leaf is 4; record 1, then delete 4.
- Two vertices 1 and 3 remain; stop.

The Prüfer code is:

\[
\boxed{(1,1,3).}
\]

### How to decode a Prüfer sequence into a tree

Given a Prüfer sequence of length `n−2` over labels `{1,...,n}`. We reconstruct the tree as follows:

1. Create an active vertex set containing all labels `1,...,n`.
2. Among active vertices, find the smallest label that does not appear in the current Prüfer sequence. That vertex is the next leaf.
3. Connect the found leaf to the first element of the sequence.
4. Remove the leaf from the active vertex set and remove the first element from the sequence.
5. Repeat until the sequence is empty; connect the two remaining active vertices with the final edge.

Example decoding `(1,1,3)` on labels `{1,2,3,4,5}`:

- The smallest label not in the sequence is 2: add edge `2−1`, remove 2 and remove the first 1.
- The sequence becomes `(1,3)`, the smallest label not appearing is 4: add edge `4−1`, remove 4 and remove the first 1.
- The sequence becomes `(3)`, the smallest label not appearing is 5: add edge `5−3`, remove 5 and remove 3.
- Two labels 1 and 3 remain: add edge `1−3`.

We obtain the exact edges `{12,14,35,13}` as in the original tree.

```text
pruferDecode(n, sequence):
    active = {1, 2, ..., n}
    edges = []

    while sequence is not empty:
        leaf = nhãn nhỏ nhất trong active
               không xuất hiện trong sequence
        v = phần tử đầu tiên của sequence
        thêm cạnh (leaf, v) vào edges
        xóa leaf khỏi active
        xóa phần tử đầu tiên của sequence

    nối hai nhãn còn lại trong active
    trả về edges
```

Each step deletes a leaf and records its unique neighbor. Because a tree always has a leaf when at least two vertices remain and the leaf-selection rule is deterministic, the encoding is unique. The decoding algorithm restores the exact leaf and edge deleted at each step. Thus the two transformations are inverses of each other.

## 5. Proving Cayley's theorem using Prüfer codes

Prüfer codes establish a bijection between:

- Labeled trees on n vertices `{1,...,n}`.
- Sequences of length `n−2`, where each position has n label choices.

The number of such sequences is:

\[
\underbrace{n\cdot n\cdots n}_{n-2\text{ positions}}
=n^{n-2}.
\]

Because each tree corresponds to a unique sequence and each valid sequence reconstructs a unique tree, the two sets of objects have the same number of elements. Hence:

\[
\boxed{\text{Number of labeled trees on n vertices}=n^{n-2}.}
\]

This is a combinatorial proof: instead of directly counting edge sets that can form a tree, we count sequences that are easier to describe.

## 6. Degree sequence of a tree via Prüfer codes

A very useful property of Prüfer codes is:

\[
\boxed{\deg(v)=1+\text{number of times label v appears in the Prüfer code}.}
\]

Each time label v appears, a leaf adjacent to v is deleted and the edge connecting it to v is recorded in the code. Finally, when v remains in the final two-vertex tree, it still has one last edge. Therefore the degree of v equals its number of occurrences plus 1.

### Counting trees with a given degree sequence

Suppose the labels are `{1,...,n}` and the specified degree sequence is:

\[
d_1,d_2,\ldots,d_n.
\]

If such a tree exists, each `d_i≥1` and:

\[
\sum_{i=1}^{n}d_i=2(n-1).
\]

In the Prüfer code, label i must appear exactly `d_i−1` times. The total number of occurrences is:

\[
\sum_{i=1}^{n}(d_i-1)=n-2,
\]

which equals the code length. The number of sequences with these occurrence frequencies is the multinomial coefficient:

\[
\boxed{
\frac{(n-2)!}{(d_1-1)!(d_2-1)!\cdots(d_n-1)!}.
}
\]

This is the number of labeled trees with the exact given degree sequence.

### Example

With n=5 and degree sequence by label `(3,2,1,1,1)`, the numbers of occurrences in the Prüfer code must be `(2,1,0,0,0)`. The number of such codes is:

\[
\frac{3!}{2!1!0!0!0!}=3.
\]

Thus there are 3 labeled trees on `{1,2,3,4,5}` where vertex 1 has degree 3, vertex 2 has degree 2, and the remaining vertices have degree 1.

If a degree sequence contains 0, the sum of degrees differs from `2n−2`, or there is a degree greater than `n−1` in a simple graph, no corresponding tree can exist. The degree-sum condition is necessary; for labeled trees, the Prüfer code formula gives the number of trees if all degrees are positive and their sum equals `2n−2`.

## 7. Counting rooted trees

A **rooted tree** is a tree with one vertex designated as the root. The root creates parent–child relationships: every non-root vertex has a unique parent, which is the vertex immediately preceding it on the unique path from the root to that vertex.

If vertices are labeled and the root is chosen arbitrarily among the n vertices, each unrooted labeled tree has n ways to choose a root. Therefore, for `n≥2`:

\[
\boxed{n\cdot n^{n-2}=n^{n-1}}
\]

is the number of labeled trees with a marked root.

If the root is already fixed to be a specific label, such as vertex 1, then each labeled tree has exactly one way to place that root; the number of trees remains:

\[
n^{n-2}.
\]

The difference is whether the root is chosen freely or specified in advance.

### Rooted trees and ordered trees

Simply marking the root is not enough to create an ordered tree. In an ordered tree, the subtrees of each vertex are also arranged from left to right. Two trees with the same parent–child relations but swapped subtree positions can be regarded as two different trees.

For example, a root with two subtrees A and B:

```text
    r             r
   / \           / \
  A   B         B   A
```

The two drawings represent the same rooted tree if order is ignored; they are two different ordered trees if left/right positions are distinguished.

## 8. Catalan numbers and ordered trees

The n-th Catalan number is defined as:

\[
\boxed{C_n=\frac{1}{n+1}\binom{2n}{n}.}
\]

The first few values:

\[
C_0=1,\quad C_1=1,\quad C_2=2,\quad
C_3=5,\quad C_4=14,\quad C_5=42.
\]

Catalan numbers count many families of combinatorial structures. Two common tree models are ordered rooted trees consisting of n edges and full binary trees with n internal nodes.

### Ordered rooted trees with n edges

The number of ordered rooted trees (plane trees) with exactly n edges is `Cₙ`.

One explanation is encoding the tree as a Dyck path of length `2n`: step down by one when following an edge from parent to child, and step up by one when returning to the parent. The path never goes below level 0 and ends at level 0. The number of Dyck paths of length `2n` is:

\[
C_n=\frac1{n+1}\binom{2n}{n}.
\]

### Full binary trees

A full binary tree is a rooted tree in which each node has either 0 or 2 children. If there are n internal nodes (nodes with two children), the number of leaves equals `n+1` and the total number of nodes is `2n+1`.

If left child and right child positions are distinguished, the number of full binary tree shapes with n internal nodes is:

\[
\boxed{C_n.}
\]

We can derive the recurrence by considering the left subtree and right subtree of the root. If the tree has n internal nodes, suppose the left subtree has i internal nodes, then the right subtree has `n−1−i` internal nodes. Therefore:

\[
\boxed{C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i},\qquad C_0=1.}
\]

### Example

With n=3 internal nodes, the number of ordered full binary trees is:

\[
C_3=C_0C_2+C_1C_1+C_2C_0
=2+1+2=5.
\]

The number 5 is also the number of ordered rooted trees with 3 edges. The two interpretations use structurally different parameters; one must state clearly whether n counts edges or internal nodes.

## 9. Binary search trees and Catalan numbers

With n distinct keys fixed in increasing order, the number of different binary search tree (BST) shapes is `Cₙ`.

Reason: if the k-th key is chosen as the root, there are `k−1` smaller keys that must lie in the left subtree and `n−k` larger keys that must lie in the right subtree. Let `Bₙ` be the number of BST shapes on n keys; we have:

\[
B_n=\sum_{k=1}^{n}B_{k-1}B_{n-k},
\qquad B_0=1.
\]

This is the Catalan recurrence after reindexing, so `Bₙ=Cₙ`.

For example, with three keys `1,2,3`, there are 5 different BST shapes. The root key can be 1, 2, or 3; the subtrees are determined by keys smaller than or larger than the root.

Catalan numbers count tree **shapes** when the key ordering is fixed. If assignments of arbitrary keys to nodes are also counted, that is a different problem.

## 10. Counting spanning trees using the Matrix-Tree theorem

Cayley's theorem applies directly only to complete graphs. For an arbitrary undirected graph, we can count the number of **spanning trees** using the Matrix-Tree Theorem.

Given an undirected graph with n vertices. Construct the Laplacian matrix:

\[
L=D-A,
\]

where:

- D is the diagonal matrix with entry `Dᵢᵢ` equal to the degree of vertex i.
- A is the adjacency matrix; `Aᵢⱼ` is the number of edges connecting i and j in a simple graph.

Delete a row and column with the same index from L to obtain the submatrix `L'`. If the graph is connected, the Matrix-Tree theorem states that:

\[
\boxed{\tau(G)=\det(L'),}
\]

where `τ(G)` is the number of spanning trees of G. For a disconnected graph, the number of spanning trees covering all vertices is 0 and the corresponding determinant is also 0.

### Example: the triangle graph

The graph `K₃` has Laplacian matrix:

\[
L=\begin{bmatrix}
2&-1&-1\\
-1&2&-1\\
-1&-1&2
\end{bmatrix}.
\]

Remove row 3 and column 3:

\[
L'=\begin{bmatrix}2&-1\\-1&2\end{bmatrix}.
\]

Determinant:

\[
\det(L')=2\cdot2-(-1)(-1)=3.
\]

Thus `K₃` has 3 spanning trees, matching Cayley's theorem `3^(3−2)=3`.

The Matrix-Tree theorem also applies to weighted graphs by interpreting the determinant as the sum of weights of spanning trees, where the weight of a tree is the product of its edge weights. In this lesson, we only use the unweighted undirected graph case.

## 11. Choosing the appropriate counting method

| Object to count | Method/formula |
|---|---|
| Labeled undirected trees on n vertices | Cayley: `n^(n−2)` |
| Labeled trees with specified degree sequence | Prüfer code and multinomial coefficient |
| Labeled trees, root chosen freely | `n^(n−1)` for `n≥2` |
| Labeled trees, root fixed beforehand | `n^(n−2)` for `n≥2` |
| Ordered rooted trees with n edges | Catalan `Cₙ` |
| Full binary trees with n internal nodes, left/right distinguished | Catalan `Cₙ` |
| BST shapes on n ordered keys | Catalan `Cₙ` |
| Spanning trees of graph G | Matrix-Tree theorem |

A problem may contain multiple layers of structure. For example, if vertices are labeled while the tree also has a root and child ordering, all features considered distinct must be accounted for; one cannot directly use the unlabeled Catalan formula or Cayley's formula while ignoring those conditions.

## 12. Applications in computer science

### Spanning trees in networks

A connected network may contain many cycles. A spanning tree keeps all vertices yet chooses an edge set sufficient to connect the network without cycles. A spanning tree has exactly `n−1` edges.

In communication networks, spanning trees can be used to create loop-free connection structures. Counting spanning trees tells how many ways exist to choose a connection structure minimal in edge count.

### Syntax trees and expressions

An expression can be represented by a syntax tree. If operand order and node types are distinguished, counting syntax trees relates to families of ordered trees or binary trees. Catalan numbers appear in the number of ways to parenthesize a product of n operands or the number of binary tree shapes with n internal nodes.

For example, the number of full parenthesizations for the product `a·b·c·d` is `C₃=5`. Each parenthesization corresponds to a different binary tree shape.

### Binary search trees

For n sorted keys, `Cₙ` is the number of possible BST shapes. The shape affects tree height and search performance; not all shapes are equally balanced.

### State spaces and encoding

Prüfer codes allow representing a labeled tree as a shorter sequence: an n-vertex tree is encoded by `n−2` labels. This representation is useful in tree generation algorithms, searching tree spaces, and optimization problems on trees.

### Testing tree algorithms

Counting formulas help estimate the number of input structures that need to be tested. For example, there are `n^(n−2)` labeled trees on n vertices; as n grows, the number of cases grows very fast. A program that exhaustively tests all trees may only be suitable for small n, whereas for large n one must exploit structure or use specialized algorithms.

## 13. Common mistakes

- **Confusing labeled trees with unlabeled trees:** Cayley counts trees on fixed labels; changing labels can create a new tree.
- **Using `n^(n−2)` for ordered trees:** Cayley's formula does not count left/right positions or subtree ordering.
- **Forgetting the n=1 case:** a one-vertex tree has exactly one structure, yet Cayley's formula is normally stated for `n≥2`.
- **Confusing a fixed root with a freely chosen root:** a freely chosen root creates an extra factor of n choices; a fixed root does not multiply by n.
- **Encoding Prüfer until one vertex remains:** one must perform exactly `n−2` steps, stopping when two vertices remain.
- **Choosing an arbitrary leaf when an example asks for the standard code:** the standard Prüfer code rule selects the leaf with the smallest label for unique encoding.
- **Decoding using a leaf that appears in the sequence:** at each step one must choose the smallest label not appearing in the remaining part of the sequence.
- **Forgetting the final edge:** after the Prüfer sequence is empty, the two remaining active vertices must be connected.
- **Confusing occurrence count with degree:** the degree of label v equals the number of occurrences of v plus 1.
- **Confusing Catalan parameters:** ordered trees are usually counted by edge count; full binary trees are counted by internal node count.
- **Counting binary trees without specifying left/right:** left child and right child positions are usually considered distinct.
- **Using Cayley for an arbitrary graph:** for non-complete graphs, a method such as the Matrix-Tree theorem is needed.
- **Assuming a valid degree sum is enough to guarantee a tree:** structural and degree-sequence conditions are also needed.

## 14. Procedure for solving tree counting problems

When encountering a tree counting problem, do the following:

1. **Identify the object:** labeled or unlabeled tree; rooted or unrooted; ordered or unordered children; binary tree or general tree.
2. **Identify the size parameter:** whether vertex count, edge count, internal node count, or leaf count is given.
3. **Use tree properties:** with n vertices, a tree has `n−1` edges; a tree has at least two leaves if `n≥2`.
4. **Choose the tool:** Cayley/Prüfer for labeled trees; Catalan for suitable ordered tree families; Matrix-Tree for spanning trees of general graphs.
5. **Check conditions:** verify the domain of n, the degree sequence, and root/order conventions.
6. **Count:** apply bijection, recurrence, multinomial coefficient, or determinant.
7. **Check small examples:** test n=2, 3, or 4 by enumeration to catch model mistakes.
8. **Interpret the result:** state clearly which object the formula counts and which differences count as a new configuration.

## 15. Self-check exercises

**Exercise 1 – Basic properties.** A tree has 12 vertices. How many edges does it have? If the tree has at least two vertices, what can be concluded about the number of leaves?

**Exercise 2 – Cayley.** Compute the number of labeled trees on 4, 5, and 6 vertices. Explain why changing labels can produce a different tree.

**Exercise 3 – Prüfer code.** Encode the tree with edges `{12,13,14,35}` into a Prüfer sequence. Then decode the resulting sequence to verify.

**Exercise 4 – Degree sequence.** How many labeled trees on `{1,2,3,4,5}` have degree sequence `(3,2,1,1,1)` by label? Use occurrence counts in the Prüfer code to compute.

**Exercise 5 – Rooted trees.** With 5 labels, compute the number of labeled trees if the root is chosen arbitrarily. Compare with the case where the root is fixed to label 1.

**Exercise 6 – Catalan.** Compute `C₄` using the closed-form formula and using the recurrence. Interpret the result as the number of full binary trees with 4 internal nodes.

**Exercise 7 – Parenthesization.** How many ways are there to fully parenthesize the product `a·b·c·d·e` if operand order is preserved? Use Catalan numbers.

**Exercise 8 – Matrix-Tree.** Construct the Laplacian matrix of the triangle graph `K₃`, delete one row and column, and compute the determinant to count spanning trees.

**Comprehensive exercise:** A labeled graph with 5 vertices has degree sequence `(2,2,2,1,1)`. Determine the number of occurrences of each label in the Prüfer code; compute the number of codes with those frequencies; explain why each code determines a unique tree; then compare the result with the total number of labeled trees on 5 vertices by Cayley's theorem and state what fraction of all trees the group with the given degree sequence accounts for.

Tree counting begins by clearly identifying the type of tree and which features are considered distinct. For labeled trees, Prüfer codes turn trees into sequences and yield Cayley's theorem along with the degree-sequence counting formula. For ordered trees or binary trees, Catalan numbers describe the shapes; for spanning trees of a general graph, the Matrix-Tree theorem turns the problem into a determinant. Choose the right model before computing so the formula reflects the exact object being counted.

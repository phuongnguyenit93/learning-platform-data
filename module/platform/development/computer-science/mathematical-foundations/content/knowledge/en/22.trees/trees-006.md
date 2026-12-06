# Ordered trees vs. unordered trees

## 1. Rooted trees and parent–child relations

A **tree** in graph theory is a connected undirected graph with no cycles. When one vertex is chosen as the **root**, we obtain a rooted tree. The root creates parent–child relations:

- The root has no parent.
- Every non-root vertex has a unique parent: the vertex immediately preceding it on the unique path from the root to that vertex.
- Vertices with the same parent are called siblings.
- A vertex with no children is called a leaf.

In this lesson, we consider finite rooted trees. Two trees are considered to have the same form if there is an isomorphism preserving the root and the parent–child structure. We do not yet consider distinct labels on vertices; the role of labels will be distinguished in a later section.

Rooted trees allow describing hierarchical data such as directories, syntactic structures, decision trees, and hierarchical structures in algorithms. However, when modeling, one must determine whether the children of a vertex have fixed positions or simply form a set of branches.

## 2. Ordered rooted trees

An **ordered rooted tree** is a rooted tree in which the children of each vertex are arranged in a linear order. We can refer to the children as the first child, second child, third child, etc.

The ordering is defined separately at each vertex. If a vertex has three children, swapping the first child and third child changes the ordered tree, unless the corresponding branches do not create a difference in the structure under consideration.

An ordered rooted tree is also commonly called a rooted plane tree. The word "plane" here refers to how the branches are ordered around the rooted structure; we do not use it to refer to the planarity of an arbitrary graph in the plane.

**Example.** Consider root \(r\) with two children:

- One child is leaf \(a\).
- The other child is vertex \(b\), and \(b\) has two children \(c,d\).

If the child order of \(r\) is \(a\) before \(b\), we have one ordered tree. If the order is \(b\) before \(a\), we have a different ordered tree. The connectivity structure has not changed, but the left–right positions of the two branches have swapped.

In an ordered adjacency list representation, each vertex's child list stores this exact order. For example:

~~~text
children(r) = [a, b]
children(b) = [c, d]
children(a) = []
children(c) = []
children(d) = []
~~~

If we change the child list of r to [b, a], we have described a different ordered tree.

## 3. Unordered rooted trees

An **unordered rooted tree** is a rooted tree in which the children of a vertex are not assigned an ordering. The children form a set of branches; changing the positions of sibling branches does not change the tree.

With the example from the previous section, the two child-list writings [a, b] and [b, a] describe the same unordered rooted tree. We only care that the root has two branches: one branch is a leaf and one branch has two leaf children.

An isomorphism between two unordered rooted trees must preserve the root and adjacency relations, but is allowed to permute the children of the same vertex. Therefore:

- In an ordered tree, the position of each branch is part of the structure.
- In an unordered tree, only the collection of branch shapes matters; the order in which the branches are listed does not matter.

One way to store an unordered tree is to use a set or a child list where element order carries no meaning. If a list is used for implementation convenience, two lists in different orders must not be treated as two different trees.

## 4. Branch order differs from vertex labels

Two concepts often confused are **child order** and **vertex labels**. These are two independent properties.

- Child order indicates how sibling branches are ordered before or after one another.
- Vertex labels are data attached to each vertex, such as a name, identifier, or value.

An unordered tree can still have labels. When labels are significant, an isomorphism must preserve labels; when counting unlabeled trees, labels are ignored.

For example, the root has two children labeled A and B. If labels are significant, swapping the two labels changes the labeled structure, even if the tree is unordered. Conversely, if labels are ignored, two trees differing only in vertex names can be considered the same form.

| Property | Question to answer | When swapping two sibling branches |
|---|---|---|
| Ordered tree | Which branch comes first, which comes after? | Usually creates a different tree |
| Unordered tree | What child branches exist? | Does not create a different tree |
| Labeled tree | What data does each vertex carry? | Depends on whether labels are swapped |
| Unlabeled tree | Only consider structural shape? | Ignores vertex names |

When a problem asks to count trees, it is necessary to specify whether trees are rooted or unrooted, whether children are ordered or unordered, and whether vertex labels are distinguished.

## 5. Counting ordered rooted trees using Catalan numbers

Let \(p_n\) be the number of unlabeled ordered rooted tree forms with exactly \(n\) edges. A tree with only a root and no edges counts as one tree, so \(p_0=1\).

An ordered rooted tree consists of a root and an ordered sequence of subtrees. Each subtree is connected to the root by an edge. If we ignore the connecting edge, the subtree part is a smaller ordered rooted tree.

Let \(P(x)\) be the generating function by edge count:

\[
P(x)=\sum_{n\ge0}p_nx^n.
\]

Each subtree contributes a factor of \(x\) for the edge connecting to the root and a factor of \(P(x)\) for its internal structure. Since the number of subtrees can be 0, 1, 2, ... and their order is preserved, we have

\[
P(x)=1+xP(x)+(xP(x))^2+\cdots
=\frac{1}{1-xP(x)}.
\]

Hence

\[
P(x)=1+xP(x)^2.
\]

Comparing coefficients of \(x^n\), we obtain

\[
p_0=1,\qquad
p_n=\sum_{i=0}^{n-1}p_i p_{n-1-i}
\quad(n\ge1).
\]

This is precisely the Catalan recurrence. Therefore,

\[
\boxed{p_n=C_n=\frac{1}{n+1}\binom{2n}{n}}.
\]

The numbers of ordered rooted trees with \(n\) edges are:

| Number of edges \(n\) | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Number of ordered rooted trees \(p_n\) | 1 | 1 | 2 | 5 | 14 |

### 5.1. Bijection with valid parenthesis sequences

We can encode an ordered rooted tree as a valid parenthesis sequence:

1. Start at the root.
2. Whenever moving from a vertex down to a child, write an opening parenthesis.
3. When returning from that child back to its parent, write a closing parenthesis.
4. Traverse children in the given order.

Each edge is traversed downward once and upward once, so the sequence has \(n\) pairs of parentheses. In every prefix, the number of downward steps is no less than the number of upward returns; at the end, the two counts are equal. Thus we obtain a valid parenthesis sequence.

Conversely, a valid parenthesis sequence can be read by creating a child vertex upon seeing an opening parenthesis and returning to the parent upon seeing a closing parenthesis. The order of appearance of opening parentheses determines the order of the children. The two transformations are inverses of each other, so this is a bijection.

Since the number of valid parenthesis sequences with \(n\) pairs is \(C_n\), we also deduce that the number of ordered rooted trees with \(n\) edges is \(C_n\).

## 6. Counting unordered rooted trees

Let \(u_n\) be the number of unlabeled unordered rooted tree forms with \(n\) edges. The difference when counting is that the subtrees of the root form a **multiset**: there can be multiple subtrees of the same shape, and permuting them does not create a new structure.

For ordered trees, we count sequences of subtrees. For unordered trees, we count multisets of subtrees. Therefore, the Catalan recurrence from the previous section cannot be used directly.

One way to describe this with generating functions is to count by vertex count. Let \(t_m\) be the number of unordered rooted tree forms with \(m\) vertices and set

\[
T(x)=\sum_{m\ge1}t_mx^m.
\]

Each tree consists of a root together with a multiset of unordered rooted trees as child branches. For each subtree shape with \(j\) vertices, we can choose the number of copies to be 0, 1, 2, ...; the corresponding contribution is

\[
1+x^j+x^{2j}+\cdots=\frac{1}{1-x^j}.
\]

There are \(t_j\) subtree shapes with \(j\) vertices. Multiplying the choices over all sizes and all subtree shapes, and multiplying by \(x\) for the root, we get

\[
\boxed{
T(x)=x\prod_{j\ge1}(1-x^j)^{-t_j}
}.
\]

This is a formal generating function identity: to find the coefficient of a fixed degree, only finitely many possible subtree sizes need to be considered.

The first few values:

| Number of vertices \(m\) | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Number of unordered rooted trees \(t_m\) | 1 | 1 | 2 | 4 | 9 |

Since a tree with \(m\) vertices has \(m-1\) edges, we have \(u_n=t_{n+1}\). Thus:

| Number of edges \(n\) | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Number of unordered rooted trees \(u_n\) | 1 | 1 | 2 | 4 | 9 |

This sequence differs from the Catalan sequence. There is no simple Catalan formula for the number of unordered rooted trees; counting must account for repeated branches and symmetries among branches.

## 7. Intuitive example: why are the counts different?

With 3 edges, there are 5 ordered rooted tree forms, yet only 4 unordered rooted tree forms.

The four unordered structural forms can be described as follows:

1. A path consisting of 3 edges starting from the root.
2. The root has one child, and that child has two leaf children.
3. The root has three children, all of which are leaves.
4. The root has two children: one child is a leaf, and the other child has one leaf child.

In the fourth form, ordered trees distinguish two cases: the leaf branch comes before the branch with one child, or comes after that branch. These two cases merge into a single form when order is dropped. The remaining three forms do not create additional differences by permuting children.

Thus,

\[
5\text{ ordered trees}\quad\longrightarrow\quad
4\text{ unordered trees}.
\]

This is why the number of unordered trees cannot be computed by taking the number of ordered trees and dividing by the factorial of the number of children. Vertices can have different numbers of children, and many branches have identical shapes.

## 8. Representation and comparison in computer science

The choice of tree model directly affects how data is stored, compared, and processed.

### 8.1. Structures where order is meaningful

In an abstract syntax tree (AST), the children of a node usually correspond to components with fixed positions. For example, a subtraction node has a left operand and a right operand:

The two expressions \(a-b\) and \(b-a\) have different syntactic structures and generally produce different results. Therefore, swapping the two children of a subtraction node creates a different syntax tree.

Similarly, in a tree representing a list or a decision tree with left–right branches, child order is part of the data.

### 8.2. Structures where order is not meaningful

In a hierarchical model where sibling branches are merely a set of subgroups, the listing order does not change the structure. For example, if a node represents a set of direct subordinate components without assigning positions, two listings of the same components are equivalent.

When stored as lists, the order can change due to how data is read or traversed. If the problem treats the tree as unordered, the comparison algorithm must not rely on element positions in a list.

### 8.3. Canonical encoding for comparing trees

For an ordered rooted tree, we can encode recursively by keeping the order of the children's encodings unchanged. For an unordered rooted tree, we encode each subtree, sort the encodings, and concatenate them.

A simple encoding form for unlabeled trees:

~~~text
Canonical(node):
    childCodes = []
    for child in children(node):
        childCodes.append(Canonical(child))
    sort(childCodes)
    return "(" + concatenate(childCodes) + ")"
~~~

For an ordered tree, omit the sort(childCodes) operation to preserve the original order.

This encoding produces the same string for isomorphic unordered rooted trees. If vertices have labels and labels must be preserved, include the label in the encoding at each node. In practical implementations, strings, hash codes, or integer identifiers can be used for structural signatures; if hash codes are used, the possibility of collisions must be handled according to the application's accuracy requirements.

## 9. Common confusions

- **Confusing ordered trees with labeled trees:** child order describes the relative positions of branches; labels describe vertex data. An unordered tree can still have labels.
- **Confusing storage lists with mathematical meaning:** an unordered tree can be implemented using lists, but element order in the list must not be used to distinguish structures.
- **Dividing the number of ordered trees by \(k!\):** this division does not correctly eliminate symmetries in all cases. Vertices with different numbers of children and identical branches change the number of equivalent permutations.
- **Ignoring the root:** rooted trees and unrooted trees are two different models. The counting formulas in this lesson consider rooted trees.
- **Using Catalan formulas for unordered trees:** Catalan numbers count ordered rooted trees by edge count. Unordered rooted trees are counted by a different number sequence.

## 10. Self-check exercises

**Exercise 1.** A root has two children: one child is a leaf, and the other child has two leaf children. How many tree forms exist if the children are ordered? How many forms exist if they are unordered?

**Exercise 2.** Compute the number of ordered rooted trees with exactly 4 edges. Explain the formula used.

**Exercise 3.** Why are two unordered rooted trees with the same child branches stored in two different orders still considered isomorphic?

**Exercise 4.** Distinguish the syntax trees of the expressions \(a-b\) and \(b-a\) according to the concept of ordered trees.

**Exercise 5.** Can we take the number of ordered rooted trees with 3 edges, which is 5, and divide by \(3!\) to obtain the number of unordered rooted trees? Explain.

**Check answers:**

- Exercise 1: There are 2 ordered forms (the leaf branch comes before or after the branch with two leaves); there is 1 unordered form.
- Exercise 2: \(C_4=\frac{1}{5}\binom84=14\).
- Exercise 3: An unordered tree isomorphism preserves the root and parent–child relations, while allowing permutations of the children of the same vertex.
- Exercise 4: A subtraction node has two operand positions, left and right. Swapping the two operands changes the ordered tree and the expression represented.
- Exercise 5: No. Permuting branches does not act freely in the same way on every tree; identical branches can create symmetries, and vertices have different numbers of children. With 3 edges, the number of unordered rooted trees is 4, not \(5/3!\).

When modeling a hierarchical structure, determine beforehand whether branch ordering carries meaning, whether the root is distinguished, and whether vertex labels are counted. These choices determine which isomorphisms are accepted, how data is stored, and which counting formula is appropriate.

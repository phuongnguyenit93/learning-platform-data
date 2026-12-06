# Proving tree properties via structural induction

A tree is a recursive data structure: a rooted tree consists of a root node and subtrees attached beneath that root. Because the structure is built from smaller structures according to a clear rule, we can prove properties of all trees by proving the property in the base case and proving that combining subtrees preserves the property. This method is called **structural induction**.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Structural induction helps reason about syntax trees, search trees, expression trees, and recursively defined data structures.

## 1. Rooted trees built recursively

An unrooted undirected tree only describes connectivity relations among vertices. When a vertex is chosen as the **root**, we orient our view of the tree and can define:

- **Parent node**: the node immediately above another node in the direction from the root.
- **Child node**: the node immediately below a node.
- **Leaf node**: a node with no child nodes.
- **Internal node**: a node with at least one child node.
- **Subtree**: the tree consisting of a node and all of its descendants.

We use the following recursive definition for finite rooted trees:

1. **Base case:** a tree with only one root node and no child nodes is a tree.
2. **Constructor step:** take \(k\geq1\) rooted trees \(T_1,T_2,\ldots,T_k\) with pairwise disjoint node sets. Create a new node \(r\), and connect \(r\) to the root of each tree \(T_i\). Set \(r\) as the new root. The resulting structure is a rooted tree.

~~~text
          r
        / | \
       /  |  \
      T1  T2  T3
~~~

Each \(T_i\) is a subtree of the new tree. A one-node tree is the case \(k=0\), where the root node has no subtrees.

This definition describes how to build every finite rooted tree: start from one-node trees, then combine them under a new root. This is the foundation for using structural induction.

## 2. What is structural induction?

Suppose a class of objects is defined by construction rules. To prove a proposition \(P(T)\) holds for every object \(T\) in that class, we perform two steps:

1. **Base case:** prove \(P(T)\) holds for the base objects.
2. **Structural step:** assume \(P(T_1),\ldots,P(T_k)\) hold for the component objects; prove \(P(T)\) holds when building the new object \(T\) from them using the construction rule.

Once both parts are proved, \(P(T)\) holds for every object finitely constructed from those rules.

For rooted trees defined in the previous section, the structural step has the form:

\[
\left(\bigwedge_{i=1}^{k}P(T_i)\right)
\implies P(T),
\]

where \(T\) is the new tree with root \(r\) and subtrees \(T_1,\ldots,T_k\).

If \(k=0\), the new tree is simply a one-node tree and has already been handled in the base case.

### Meaning of the structural induction hypothesis

The induction hypothesis allows us to use property \(P\) of each subtree to prove the property of the parent tree. We do not assume \(P(T)\) beforehand, because \(T\) is precisely the object we need to prove it for.

An important point is to consider **all** subtrees used to build the new tree. If a tree has three subtrees, proving the property for only one subtree is not enough.

## 3. Procedure for writing a structural induction proof

When encountering a tree property, one can follow this procedure:

1. **Restate the recursive definition of the object.** Identify the base tree and the tree-combining rule.
2. **State the proposition precisely.** For example, \(P(T)\): the number of edges of \(T\) equals the number of nodes minus one.
3. **Check the base tree.** Compute both sides of the proposition on a one-node tree.
4. **Consider a general tree built from subtrees.** Name clearly the node count, edge count, or required quantities of each subtree.
5. **State the induction hypothesis.** Assume the proposition holds for each subtree.
6. **Use the construction rule to compute quantities of the new tree.** Separate the contribution of the new root and the edges connecting the root to the subtrees.
7. **Manipulate to obtain the proposition to be proved.**
8. **Conclude.** Use the principle of structural induction to assert the proposition holds for every finite tree constructed according to the definition.

A clear proof should show that every tree construction step is covered by either the base case or the structural step.

## 4. Example 1: proving a tree with n nodes has n−1 edges

We consider finite rooted trees. Let:

- \(N(T)\) be the number of nodes of tree \(T\);
- \(E(T)\) be the number of edges of tree \(T\).

Proposition to prove:

\[
\boxed{E(T)=N(T)-1.}
\]

### Base case

If \(T\) has only one root node, then:

\[
N(T)=1,\qquad E(T)=0.
\]

Therefore:

\[
E(T)=0=1-1=N(T)-1.
\]

The proposition holds for the base tree.

### Structural step

Suppose tree \(T\) is built by adding a new root \(r\) and connecting this root to the roots of \(k\) subtrees \(T_1,\ldots,T_k\).

Set:

\[
N_i=N(T_i),\qquad E_i=E(T_i).
\]

By the structural induction hypothesis, for every \(i\):

\[
E_i=N_i-1.
\]

When combining into tree \(T\):

- The new number of nodes equals one plus the sum of the numbers of nodes of the subtrees.
- The new number of edges equals the sum of the numbers of edges inside the subtrees plus \(k\) edges connecting the new root to the root of each subtree.

Therefore:

\[
N(T)=1+\sum_{i=1}^{k}N_i,
\]

\[
E(T)=k+\sum_{i=1}^{k}E_i.
\]

Substituting the induction hypothesis:

\[
\begin{aligned}
E(T)
&=k+\sum_{i=1}^{k}(N_i-1)\\
&=k+\sum_{i=1}^{k}N_i-k\\
&=\sum_{i=1}^{k}N_i\\
&=N(T)-1.
\end{aligned}
\]

Thus the proposition holds for a tree built from subtrees. Combined with the base case, by structural induction:

\[
\boxed{E(T)=N(T)-1\quad\text{for every finite rooted tree }T.}
\]

### Checking with an example

Suppose root \(r\) has three subtrees with node counts \(2,1,4\) respectively. Then the new tree has:

\[
N(T)=1+2+1+4=8.
\]

The edge counts inside the three subtrees are \(1,0,3\) respectively. Adding three edges connecting \(r\) to the root of each subtree:

\[
E(T)=1+0+3+3=7=8-1.
\]

Numerical examples help check the counting; only the structural induction proof guarantees the result holds for every number of subtrees and every valid subtree.

## 5. Example 2: a full binary tree has leaves equal to internal nodes plus one

A **full binary tree** is a rooted tree in which each node has either exactly two children or no children at all. A node with two children is an internal node; a node with no children is a leaf node.

Let:

- \(I(T)\) be the number of internal nodes;
- \(L(T)\) be the number of leaf nodes.

We prove:

\[
\boxed{L(T)=I(T)+1.}
\]

### Base case

The tree has only one root node. This node is a leaf, not an internal node:

\[
L(T)=1,\qquad I(T)=0.
\]

Therefore \(L(T)=I(T)+1\).

### Structural step

A full binary tree that is not the base tree has a root \(r\) and exactly two subtrees \(T_1,T_2\). By the induction hypothesis:

\[
L(T_1)=I(T_1)+1,
\]

\[
L(T_2)=I(T_2)+1.
\]

The new root is an internal node, while all leaf nodes lie inside the two subtrees. Hence:

\[
I(T)=1+I(T_1)+I(T_2),
\]

\[
L(T)=L(T_1)+L(T_2).
\]

Substituting the induction hypothesis:

\[
\begin{aligned}
L(T)
&=(I(T_1)+1)+(I(T_2)+1)\\
&=I(T_1)+I(T_2)+2\\
&=I(T)+1.
\end{aligned}
\]

Thus \(L(T)=I(T)+1\) holds for every finite full binary tree.

### Corollary

The total number of nodes is:

\[
N(T)=I(T)+L(T)=2I(T)+1.
\]

Therefore, the number of nodes of a full binary tree is always odd. This is a useful conclusion when checking tree structures or input data.

## 6. Example 3: the number of nodes of a rooted tree is the sum of subtree node counts plus one

For a tree \(T\) with root \(r\) and subtrees \(T_1,\ldots,T_k\), we have:

\[
\boxed{N(T)=1+\sum_{i=1}^{k}N(T_i).}
\]

This is a recurrence coming directly from the way trees are constructed. We can view it as a recursive formula to compute tree size.

**Proof by structural induction:**

- A one-node tree has \(N(T)=1\); the sum over an empty set of subtrees is \(0\), so the formula holds.
- For a tree combined from a new root and \(k\) subtrees, the vertex sets of the subtrees are disjoint and do not contain the new root. Hence the number of nodes of the new tree equals \(1\) plus the sum of node counts of the subtrees.

Thus the formula holds for every finite rooted tree.

This case illustrates an important point: sometimes the inductive step does not require complicated algebraic manipulation. We only need to express accurately how the new structure is formed from smaller structures.

## 7. Example 4: proving a recursive function correctly counts nodes

Function definition:

~~~text
countNodes(T):
    total = 1
    for mỗi cây con C của T:
        total = total + countNodes(C)
    return total
~~~

We prove the function returns the exact number of nodes of the tree.

Proposition \(P(T)\): the function *countNodes(T)* returns \(N(T)\).

**Base case:** For a one-node tree, the subtree list is empty so the loop does not run; the function returns \(1\), which equals the number of nodes of the tree.

**Structural step:** Assume the recursive call correctly returns \(N(C)\) for each subtree \(C\) of \(T\). The function initializes *total = 1* to count the root, then adds the results of all subtrees:

\[
\begin{aligned}
total
&=1+\sum_C N(C)\\
&=N(T).
\end{aligned}
\]

Thus the function returns the exact number of nodes of tree \(T\). By structural induction, the function is correct for every finite tree in the input domain.

This proof relies on the same structure as the tree definition. Each recursive call processes a smaller subtree, so the correctness of the current call follows from the correctness of the child calls.

## 8. Structural induction and induction on integers

The two methods are related yet start from different points:

| Criterion | Induction on integers | Structural induction |
|---|---|---|
| Object | Index \(n\) | Recursively constructed structure |
| Base case | Initial value \(n_0\) | Base object, e.g., one-node tree |
| Inductive step | From \(P(k)\) deduce \(P(k+1)\) | From properties of components deduce property of combined structure |
| Applications | Sequences, sums, inequalities in \(n\) | Trees, expressions, lists, recursive syntax |

The two approaches can be combined. For instance, one can use induction on tree height, yet in each step still analyze the subtrees. Structural induction is usually more natural when the object is defined directly by structure-building rules.

## 9. How to choose a proposition for induction

Not every property is easy to prove if stated too weakly or missing needed data. Identify precisely what needs to be preserved across the combining step.

### Properties additive over subtrees

Quantities such as node count, leaf count, or sum of node weights usually have a formula:

\[
F(T)=g(r)+\sum_{i=1}^{k}F(T_i),
\]

where \(g(r)\) is the contribution of the new root. In that case, the induction hypothesis on each subtree is usually sufficient.

### Properties depending on depth

If a property concerns the depth of nodes, one needs to determine how depth changes when combining trees. When adding a new root, the depth of every node in the subtrees increases by \(1\). A suitable proposition may need to describe both height or relative depth of subtrees.

For example, if \(h(T)\) is the height measured in edges on the longest path from root to leaf, then for a tree with at least one subtree:

\[
h(T)=1+\max_i h(T_i),
\]

if the height of a one-node tree is defined as \(0\).

### Properties involving all subtrees

If we want to prove a condition holds at every node, the structural step must check:

- The condition at the new root.
- The condition inside each subtree, guaranteed by the induction hypothesis.
- The new relations between the root and the root of each subtree.

One must not check only the old nodes and ignore the newly added root.

## 10. Empty rooted trees and base-case conventions

Some definitions allow the empty tree \(\varnothing\) as the base case; some definitions treat only non-empty trees as trees. Both approaches can be used, but one must be consistent.

If the empty tree is allowed:

- The empty tree has \(0\) nodes and \(0\) edges.
- A one-node tree is created by adding a root with \(0\) subtrees.
- A recursive function can return immediately upon receiving an empty tree.

If this convention is chosen, the recursive data type has two cases: an empty tree or a root node together with a list of subtrees. A node-counting function can add a branch returning \(0\) for the empty tree. If only non-empty trees are considered per the definition in section 1, the one-node tree is the base case and the function does not need an empty-tree branch. When writing proofs or pseudocode, state the convention clearly to avoid mismatch between the mathematical domain and the program input domain.

For example, the formula \(E(T)=N(T)-1\) holds for a one-node tree, but does not hold for the empty tree if substituting \(N=0,E=0\). Therefore, if extending the domain to the empty tree, one must state the formula separately or restrict it to non-empty trees.

## 11. Common mistakes

- **Checking only a one-node tree:** the base case is not enough; one must prove that the combining step preserves the property.
- **Forgetting the hypothesis for one of the subtrees:** if a tree has \(k\) subtrees, the induction hypothesis must be used for all \(k\) subtrees.
- **Not counting the new root:** when counting nodes, the root contributes \(1\); when counting edges, the edges connecting the root to subtrees contribute \(k\).
- **Miscounting connecting edges:** combining \(k\) subtrees under a new root creates exactly \(k\) new connecting edges.
- **Using non-disjoint structures without handling duplicate nodes:** the combining definition in this lesson assumes the vertex sets of subtrees are pairwise disjoint.
- **Assuming what needs to be proved:** one must not assume \(P(T)\) holds; one may only assume \(P(T_i)\) holds for the subtrees.
- **Ignoring the empty-tree definition:** one must agree on whether the empty tree belongs to the domain.
- **Confusing rooted trees with unrooted undirected trees:** parent–child relations depend on choosing a root.
- **Claiming a program is correct solely from test runs:** finite testing does not replace an inductive proof for all trees.

## 12. Self-check exercises

**Exercise 1.** A rooted tree is constructed from a new root and 4 subtrees having node counts 2, 3, 1, and 5 respectively. Compute the number of nodes of the new tree.

**Exercise 2.** Use structural induction to prove that a finite non-empty rooted tree has \(N(T)-1\) edges.

**Exercise 3.** A full binary tree has 12 internal nodes. How many leaf nodes and how many total nodes does it have?

**Exercise 4.** Why, in the structural step of proving \(E(T)=N(T)-1\), does the number of edges connecting the new root to the subtrees equal \(k\)?

**Exercise 5.** A rooted tree has 3 subtrees, each having 4, 1, and 2 edges respectively. Compute the number of edges of the new tree.

**Exercise 6.** State the difference between induction on integers and structural induction.

**Exercise 7.** A recursive function computes the total number of nodes by adding 1 for the root and then adding the results of each subtree. State the inductive proposition and the two parts of the correctness proof.

**Exercise 8.** If the empty tree is allowed in the input domain, why can the formula \(E(T)=N(T)-1\) not be applied verbatim to the empty tree?

### Suggested answers

1. \(N(T)=1+2+3+1+5=12\) nodes.
2. Base case: a one-node tree has 1 node, 0 edges. For a tree built from \(k\) subtrees \(T_i\), assume \(E(T_i)=N(T_i)-1\). Then \(E(T)=k+\sum_iE(T_i)=k+\sum_i(N(T_i)-1)=\sum_iN(T_i)=N(T)-1\).
3. Number of leaves \(L=I+1=13\). Total number of nodes \(N=I+L=25\).
4. By the tree-combining definition, the new root is connected exactly once to the root of each subtree. There are \(k\) subtrees, so there are \(k\) new connecting edges.
5. The new tree has 3 additional edges connecting the new root to the three subtrees, so the number of edges is \(4+1+2+3=10\).
6. Induction on integers moves from \(P(k)\) to \(P(k+1)\); structural induction moves from properties of the components used in construction to the property of the newly constructed structure.
7. Proposition \(P(T)\): the function returns \(N(T)\). Under the non-empty tree definition of this lesson, the base case one-node tree returns 1; the structural step assumes calls on all subtrees return correctly and adds 1 for the root to get \(1+\sum_iN(T_i)=N(T)\). If using a data type with an empty tree, add a base case returning 0.
8. For the empty tree, \(N=0,E=0\), whereas \(N-1=-1\). The formula applies only to non-empty trees; the empty case must be stated separately.

## Conclusion

Structural induction is a proof method suited to objects defined by combining smaller components. For rooted trees, we check the one-node tree and then assume the property holds for each subtree to prove it holds after adding the root and connecting edges. This method proves formulas such as \(E(T)=N(T)-1\), the relation between leaf count and internal node count in full binary trees, as well as the correctness of recursive tree-traversal functions. For a rigorous proof, adhere closely to the structural definition, handle all subtrees completely, and state the convention for the empty tree clearly.

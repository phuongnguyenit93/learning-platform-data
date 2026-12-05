# Induction on string length and tree size

In the **Induction and Invariants** chapter, this lesson presents how to use mathematical induction to prove properties of finite strings and finite trees. For strings, the natural measure is character length; for trees, we usually use the number of nodes or the structure of subtrees. When constructing a proof, we must identify the base case, how larger objects are formed, and the inductive hypothesis applied to smaller objects.

The lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Induction on strings and trees is the foundation for proving recursive algorithms, processing data structures, parsing, and verifying the correctness of structural transformations.

After the lesson, learners will be able to:

- Describe finite strings using an alphabet, the empty symbol, concatenation, and length.
- Choose base cases and inductive steps matching how strings are built.
- Prove properties about length, concatenation, and string reversal.
- Describe finite trees using node and subtree structure, and determine tree size.
- Use structural induction or strong induction on tree size to prove properties.
- Prove counting identities on trees, such as the relationship between the number of leaves and internal nodes in a full binary tree.
- Connect the inductive hypothesis to the correctness of recursive functions and data structure algorithms.

## 1. Mathematical induction and choosing an induction measure

Mathematical induction is a method for proving a statement holds for every object arranged in an order or built from smaller objects. A basic inductive proof has two parts:

1. **Base case:** prove the statement holds for the smallest object or starting case.
2. **Inductive step:** assume the statement holds for a current object, and then prove it holds for the next object created by the construction rule.

For natural numbers, we usually use `P(0)` and `P(n) → P(n+1)`. For strings and trees, an object is not just a number; we need to describe how the structure is produced. There are two related perspectives:

- **Induction on a measure:** use string length or tree size as a natural measure. When extending an object, the measure increases.
- **Structural induction:** prove the property for base structures, then prove the structure-building operation preserves the property.

Structural induction is often more natural when the data definition is recursive. Strong induction on size is useful when an object is built from multiple smaller components whose sizes do not necessarily decrease by just one unit.

## 2. Finite strings and length

Let `Σ` be an **alphabet**, i.e., a set of symbols. A **finite string** over `Σ` is a finite sequence of symbols belonging to `Σ`.

Basic concepts:

- `ε` is the empty string, containing no symbols.
- If `w` is a string and `a ∈ Σ`, then `wa` is the string obtained by appending symbol `a` to the end of `w`.
- `Σ*` is the set of all finite strings over `Σ`, including `ε`.
- `|w|` is the length of string `w`, i.e., the number of symbols in the string.

Length is defined recursively:

\[
|\varepsilon|=0,
\qquad
|wa|=|w|+1.
\]

For example, with `Σ = {a,b}`, the string `abba` has length 4; the empty string `ε` has length 0.

Concatenation of two strings `u` and `v`, denoted `uv`, is the string obtained by placing `v` immediately after `u`. Concatenation can be defined recursively on the second string:

\[
u\varepsilon=u,
\qquad
u(va)=(uv)a.
\]

This definition allows proving properties of concatenation by induction on the length of `v`.

## 3. Principle of induction on string length

To prove a property `P(w)` holds for all finite strings `w ∈ Σ*`, we use the principle:

1. **Base case:** prove `P(ε)` is true.
2. **Inductive step:** take an arbitrary string `w` and a symbol `a ∈ Σ`; assume `P(w)` is true, and then prove `P(wa)` is true.

When both parts are completed, `P(w)` holds for all finite strings over `Σ`.

The reason is that every finite string can be built from `ε` by appending one symbol at a time at the end. The base case establishes the property for the empty string; the inductive step ensures that each time a symbol is added, the property is maintained.

**Note on the empty string:** do not skip the base case `ε` merely because algorithms or examples usually process strings of at least one character. If a problem only considers nonempty strings, one can start from strings of length 1, but one must prove the length-1 case and the appropriate extension step.

## 4. Example 1: length of concatenation equals sum of lengths

We prove for all strings `u,v ∈ Σ*`:

\[
|uv|=|u|+|v|.
\]

Choose an arbitrary fixed `u` and induct on `v`.

**Base case:** if `v=ε`, by the definitions of concatenation and length:

\[
|u\varepsilon|=|u|=|u|+0=|u|+|\varepsilon|.
\]

Thus the statement holds when `v` is empty.

**Inductive step:** assume for an arbitrary string `v` we already have:

\[
|uv|=|u|+|v|.
\]

Take a symbol `a ∈ Σ`. By the definition of string concatenation:

\[
\begin{aligned}
|u(va)|
  &= |(uv)a| \\
  &= |uv|+1 \\
  &= |u|+|v|+1 \\
  &= |u|+|va|.
\end{aligned}
\]

Thus the statement holds for `va`. By induction on the length of the second string, we have:

\[
\boxed{\forall u,v\in\Sigma^*,\quad |uv|=|u|+|v|.}
\]

In the proof, `u` is kept fixed yet arbitrary. Because no special property of `u` is used, the result holds for all `u`.

## 5. Example 2: string reversal preserves length

Define string reversal `rev(w)` as follows:

\[
rev(\varepsilon)=\varepsilon,
\qquad
rev(wa)=a\,rev(w).
\]

In other words, reversing a string moves the last symbol to the front and reverses the rest.

We prove:

\[
|rev(w)|=|w|
\]

for all `w ∈ Σ*`.

**Base case:** for `w=ε`:

\[
|rev(\varepsilon)|=|\varepsilon|=0.
\]

**Inductive step:** assume `|rev(w)|=|w|`. For `a ∈ Σ`, by the definition of reversal and length of concatenation:

\[
\begin{aligned}
|rev(wa)|
  &= |a\,rev(w)| \\
  &= 1+|rev(w)| \\
  &= 1+|w| \\
  &= |wa|.
\end{aligned}
\]

Thus the property is preserved when appending a symbol. It follows that string length does not change under reversal.

For example, `rev(abcde)=edcba`; both strings have length 5. The proof shows the result holds for every string, not only this specific example.

## 6. Example 3: associativity of string concatenation

String concatenation is associative:

\[
(uv)w=u(vw)
\]

for all strings `u,v,w`. To prove it, fix `u` and `v`, and induct on `w`.

**Base case:** for `w=ε`:

\[
(uv)\varepsilon=uv=u(v\varepsilon).
\]

**Inductive step:** assume `(uv)w=u(vw)`. For a symbol `a ∈ Σ`:

\[
\begin{aligned}
(uv)(wa)
  &= ((uv)w)a \\
  &= (u(vw))a \\
  &= u((vw)a) \\
  &= u(v(wa)).
\end{aligned}
\]

The equalities use the recursive definition of concatenation and the inductive hypothesis. Thus concatenation is associative.

Associativity allows writing `uvw` without specifying where parentheses are placed. However, one should not confuse associativity with commutativity: in general `uv` differs from `vu`. For example `ab` differs from `ba`.

## 7. Finite trees and tree size

A **rooted tree** is a structure consisting of a root node and subtrees attached to that node. In this lesson, we consider finite, ordered trees with clearly specified child nodes.

To illustrate induction on full binary trees, use the recursive definition:

- `Leaf` is a tree having only one leaf node.
- If `L` and `R` are two full binary trees, then `Branch(L,R)` is a tree having a root node with two subtrees left `L` and right `R`.

Every tree is generated by finitely many applications of these two rules. The size `size(T)` is the number of nodes in the tree:

\[
size(Leaf)=1,
\]

\[
size(Branch(L,R))=1+size(L)+size(R).
\]

For a tree `T`, its subtrees are smaller than `T` in size because:

\[
size(L)<size(T),\qquad size(R)<size(T).
\]

This strict decrease condition is the basis for applying strong induction on tree size.

## 8. Structural induction on trees

For full binary trees defined above, to prove a property `P(T)` holds for every tree, we perform:

1. **Base case:** prove `P(Leaf)` is true.
2. **Structural step:** assume `P(L)` and `P(R)` hold for any two trees; prove `P(Branch(L,R))` is true.

When both parts are complete, `P(T)` holds for every finite full binary tree.

This is structural induction because the inductive step relies directly on the tree-building rules. The inductive hypothesis is applied to both subtrees, not just one subtree.

### 8.1. Strong induction on tree size

The same idea can be stated in terms of size `n`. Let `P(n)` be the statement "every full binary tree with exactly `n` nodes satisfies the property to be proved". We use strong induction:

- Base case: check all trees of the smallest size, here `n=1`.
- Inductive step: assume `P(k)` holds for all `k<n`; consider a tree `T` with `n` nodes. If `T` is a leaf, handle it by the base case. If `T=Branch(L,R)`, both subtrees have size smaller than `n`, so use the inductive hypothesis to deduce the property for `L` and `R`, and then prove it for `T`.

Strong induction is suitable because the sizes of the two subtrees can differ and need not equal `n-1`. Assuming only that the property holds for size `n-1` is usually not enough to handle both subtrees.

## 9. Example 4: number of leaves and internal nodes in a full binary tree

For a full binary tree `T`, let:

- `L(T)` be the number of leaf nodes.
- `I(T)` be the number of internal nodes (nodes with exactly two children).

We prove:

\[
\boxed{L(T)=I(T)+1.}
\]

**Base case:** if `T=Leaf`, the tree has one leaf and no internal nodes:

\[
L(T)=1,\qquad I(T)=0.
\]

Therefore `L(T)=I(T)+1`.

**Structural step:** assume the property holds for two subtrees `A` and `B`:

\[
L(A)=I(A)+1,
\qquad
L(B)=I(B)+1.
\]

Consider the tree `T=Branch(A,B)`. The root is an internal node, so:

\[
L(T)=L(A)+L(B),
\]

\[
I(T)=1+I(A)+I(B).
\]

Substitute the inductive hypothesis:

\[
\begin{aligned}
L(T)
  &= L(A)+L(B) \\
  &= (I(A)+1)+(I(B)+1) \\
  &= I(A)+I(B)+2 \\
  &= I(T)+1.
\end{aligned}
\]

Thus the property is preserved when combining two subtrees into a new tree. By structural induction, every finite full binary tree has one more leaf than internal nodes.

For example, a tree with only a root leaf has `L=1`, `I=0`. A tree with an internal root and two leaf children has `L=2`, `I=1`. A tree with an internal root, left subtree a leaf, and right subtree having one internal node and two leaves has `L=3`, `I=2`. All cases satisfy the formula.

## 10. Example 5: number of edges of a finite tree equals number of nodes minus one

We can extend the idea to finite rooted trees with an arbitrary number of children. Define a tree as consisting of a root node and a finite list of subtrees `T₁,...,Tₖ`. The case `k=0` is a leaf.

Let `V(T)` be the number of nodes and `E(T)` be the number of edges. When attaching the subtrees to the root:

\[
V(T)=1+\sum_{i=1}^{k}V(T_i),
\]

\[
E(T)=k+\sum_{i=1}^{k}E(T_i).
\]

The number `k` in the edge formula counts the edges connecting the root to the root of each subtree.

We prove `E(T)=V(T)-1` by structural induction.

**Base case:** a tree with only a root, `k=0`. Then `V(T)=1`, `E(T)=0`, so `E(T)=V(T)-1`.

**Inductive step:** assume for every subtree `Tᵢ` we have `E(Tᵢ)=V(Tᵢ)-1`. Then:

\[
\begin{aligned}
E(T)
  &= k+\sum_{i=1}^{k}E(T_i) \\
  &= k+\sum_{i=1}^{k}(V(T_i)-1) \\
  &= k+\sum_{i=1}^{k}V(T_i)-k \\
  &= \sum_{i=1}^{k}V(T_i) \\
  &= V(T)-1.
\end{aligned}
\]

Thus every finite rooted tree under this definition has a number of edges equal to the number of nodes minus one. The case `k=0` is also covered because the empty sum equals 0.

## 11. Induction measure, subtrees, and recursive functions

An inductive proof for a recursive algorithm usually mirrors the structure of the program:

| Component in proof | Component in recursive function |
|---|---|
| Base case of induction | Stopping case (base case) |
| Smaller object | Sub-input or subtree |
| Inductive hypothesis | Recursive result is correct for smaller inputs |
| Inductive step | Combine sub-results to produce the result for the current input |
| Strictly decreasing measure | Guarantees recursion progresses toward the stopping case |

For example, a function counting the nodes of a full binary tree can be written:

```text
size(Leaf) = 1
size(Branch(left, right)) =
    1 + size(left) + size(right)
```

To prove the function returns the exact number of nodes, we use structural induction: the leaf case returns 1; the internal node case adds 1 to the correct results of the two subtrees. The proof structure matches the definition structure and the function implementation.

For recursive algorithms on strings, string length is usually the decreasing measure. For instance, a function processing `w` by processing `w` without its last character must ensure the substring has length `|w|-1`, and the `ε` case must be handled separately.

## 12. Choosing induction by length, size, or height?

The induction measure must match how objects are shrunk or extended.

| Object or algorithm | Commonly used measure | Reason |
|---|---|---|
| Finite string | Length `|w|` | Removing or adding one symbol decreases or increases length by one |
| Linked list | Number of nodes | The tail has fewer nodes than the original list |
| Recursive tree | Number of nodes or height | Subtrees have smaller size and height than the parent tree |
| Expression structure | Number of syntax nodes | Subexpressions are smaller than the enclosing expression |
| Divide-and-conquer algorithm | Input size | Subproblems have smaller size than the current input |

Not every recursion decreases by exactly one unit. If sub-sizes can decrease by various amounts, strong induction is usually the natural choice. If structures are built from constructors, structural induction keeps close to the data definition.

Tree height can also be used as a measure, but one must clearly specify the convention for the height of a leaf tree, such as height 0 if measuring the number of edges on the longest root-to-leaf path, or height 1 if measuring the number of nodes on that path. Do not mix the two conventions in the same proof.

## 13. Common mistakes when inducting on strings and trees

| Mistake | Why is it invalid? | How to fix |
|---|---|---|
| Skipping the empty string | Has not handled the base object of `Σ*` | Prove `P(ε)` or state the domain includes only nonempty strings |
| Inductive step does not apply to all symbols | Only proves one kind of extension | Take an arbitrary `a ∈ Σ` |
| Using the inductive hypothesis for the object being proved | Circular reasoning | Use the hypothesis only for shorter strings or smaller subtrees |
| For trees, inspecting only one subtree | Omits the remaining structure | Use the inductive hypothesis for all subtrees |
| Using weak induction on `n-1` when subtrees have any size smaller than `n` | No hypothesis for some sub-sizes | Use strong induction or structural induction |
| Confusing binary tree with full binary tree | May misapply leaf and internal node counting formulas | State clearly whether each internal node has exactly two children or may lack a child |
| Failing to prove the measure decreases | Does not guarantee recursion terminates or inductive hypothesis applies | Show each subcomponent's size is smaller than the parent object |
| Checking only a few sample structures | Examples do not prove for all strings or trees | Complete the base case and general inductive step |

A good inductive proof must show that every object in the stated scope is built from the base cases by the rules considered. If the structure definition has another constructor, the inductive step must cover that constructor.

## 14. Procedure for constructing an inductive proof

When you need to prove a property of strings or trees, you can follow these steps:

1. **State the object domain clearly:** all strings over which alphabet, or all trees under which definition.
2. **State the property:** write `P(w)` or `P(T)` with variables and quantities explained.
3. **Choose the measure or structure:** string length, tree size, height, or constructors.
4. **Identify the base cases:** empty string, leaf tree, or smallest structure according to the definition.
5. **Write the inductive hypothesis:** state precisely which property is assumed true for which strings/trees.
6. **Prove the extension step:** use the recursive definition and inductive hypothesis to deduce the property for the new object.
7. **Conclude with the exact scope:** conclude only for the type of strings/trees and domain covered by the proof.

Before finishing, check:

- Does the base case cover every form of the smallest structure?
- Does each constructor have a corresponding inductive step?
- Are the subcomponents truly smaller than the current object?
- Is the inductive hypothesis strong enough for all subcomponents?
- Do counting equalities account for both the root node and edges connecting subtrees?
- Is the conclusion based on the exact definition of the tree (binary, full binary, or multi-way tree)?

## 15. Takeaways

- Finite strings are built from the empty string by appending one symbol at a time; induction on length uses `ε` as the base case.
- When proving on strings, the inductive step must consider an arbitrary new symbol in the alphabet.
- Finite trees are built from base cases and constructors; structural induction follows this construction closely.
- For trees with multiple subtrees, an inductive hypothesis is needed for all subtrees; strong induction on size handles cases where sub-sizes decrease unevenly.
- The formula `L=I+1` applies only to finite full binary trees under the definition where every internal node has exactly two children.
- Correctness proofs of recursive functions usually mirror the base case and inductive step of the data structure.
- Always clearly define the domain, measure, base cases, and extension rules before starting the proof.

# Exponential generating functions for labeled objects

## 1. Why do we need exponential generating functions?

In combinatorics and computer science, many objects are formed from elements with distinct labels. For example, we count the number of permutations of a user set \(\{1,2,\ldots,n\}\), the number of ways to partition a set of tasks with identifiers into groups, or the number of graphs whose vertices are numbered. Two structures differing only in the label of an element are still considered two different structures.

When the number of elements varies with \(n\), we need a way to store the entire counting sequence \(a_0,a_1,a_2,\ldots\) in one algebraic expression. **Exponential generating functions** (abbreviated EGF) suit labeled problems because their coefficients are divided by the factorial \(n!\).

If \(a_n\) is the number of structures that can be formed on a given set of exactly \(n\) labels, the exponential generating function of that sequence is

\[
\boxed{A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}}.
\]

Conversely, if \(A(x)\) is known, we recover the number of structures by

\[
\boxed{a_n=n!\,[x^n]A(x)},
\]

where \([x^n]A(x)\) is the coefficient standing in front of \(x^n\) in the expansion of \(A(x)\).

Exponential generating functions are a tool for representing and manipulating counting sequences. They are especially useful when a structure is assembled from smaller structures on disjoint label sets.

## 2. Meaning of labels and the \(n!\) factor

We adopt the convention that the standard label set of \(n\) elements is

\[
[n]=\{1,2,\ldots,n\}.
\]

The number \(a_n\) counts structures on this exact label set. Because labels are distinct, changing labels can create a different structure. For instance, on the set \(\{1,2,3\}\), the two permutations \(1\mapsto2\mapsto3\mapsto1\) and \(1\mapsto3\mapsto2\mapsto1\) are two different permutations.

In an EGF, we record \(a_n\) in the form of the coefficient \(a_n/n!\). Factorials arise naturally when distributing labels among components. If we choose \(k\) labels out of \(n\) labels to form the first component, there are \(\binom nk\) ways to choose. Therefore, multiplying two EGFs will automatically generate the required binomial coefficient.

This point creates an important difference between the two types of generating functions:

| Type | Representation | Commonly used when |
|---|---|---|
| Ordinary generating function (OGF) | \(\displaystyle A(x)=\sum_{n\ge0}a_nx^n\) | Counting configurations independent of labels, or quantity distribution problems |
| Exponential generating function (EGF) | \(\displaystyle A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}\) | Counting structures on sets of elements with distinct labels |

One should not choose EGF just because a problem has variable \(n\). One must determine the meaning of the labels: if elements are distinct objects and relabeling changes the structure being counted, EGF is usually the natural choice.

## 3. Basic examples

### 3.1. Permutations of labeled elements

The number of permutations of \(n\) distinct elements is \(a_n=n!\). Therefore

\[
A(x)=\sum_{n\ge0}n!\frac{x^n}{n!}
=\sum_{n\ge0}x^n
=\boxed{\frac{1}{1-x}}.
\]

The \(n=0\) term corresponds to the empty permutation, consisting of zero elements. If the problem only considers \(n\ge1\), we drop the constant term and get \(x/(1-x)\).

### 3.2. A cycle on a label set

A cycle containing exactly \(k\) distinct labels has \((k-1)!\) circular arrangements. We fix one label as the starting point, then arrange the remaining \(k-1\) labels around the circle. Therefore the EGF of a non-empty cycle is

\[
C(x)=\sum_{k\ge1}(k-1)!\frac{x^k}{k!}
=\sum_{k\ge1}\frac{x^k}{k}
=\boxed{\log\frac{1}{1-x}}.
\]

### 3.3. Partitioning a labeled set

A partition of a label set is a way to divide the set into non-empty blocks, without considering order among the blocks. For a non-empty block of labels, the EGF is

\[
B(x)=\sum_{n\ge1}\frac{x^n}{n!}=e^x-1.
\]

A partition is an unordered set of such blocks, in which the blocks use disjoint label sets and cover all labels. The EGF of the set of blocks is

\[
P(x)=\exp(B(x))=\boxed{\exp(e^x-1)}.
\]

If \(B_n\) denotes the number of partitions of a set with \(n\) elements (the \(n\)-th Bell number), we have

\[
\exp(e^x-1)=\sum_{n\ge0}B_n\frac{x^n}{n!}.
\]

For example, the set \(\{1,2,3\}\) has 5 partitions:

- \(\{\{1,2,3\}\}\)
- \(\{\{1\},\{2,3\}\}\)
- \(\{\{2\},\{1,3\}\}\)
- \(\{\{3\},\{1,2\}\}\)
- \(\{\{1\},\{2\},\{3\}\}\)

Therefore \(B_3=5\), matching the coefficient of \(x^3/3!\) in the EGF above.

## 4. Operations on exponential generating functions

The following operations correspond to ways of combining labeled structures. When using them, one must clearly determine whether components share labels or must use disjoint label sets.

### 4.1. Disjoint union of two structure classes

Suppose two structure classes \(A\) and \(B\) do not intersect, with EGFs \(A(x)\) and \(B(x)\) respectively. Each object belongs to exactly one of the two classes, so the EGF of the disjoint union is

\[
A(x)+B(x).
\]

At the count level, if the two classes have \(a_n\) and \(b_n\) structures on the same set of \(n\) labels, the union class has \(a_n+b_n\) structures.

### 4.2. Product: pairing two structures on disjoint label sets

Suppose a new structure consists of one component of type \(A\) and one component of type \(B\), where the two components use two disjoint label sets and together cover the initial label set. If their EGFs are \(A(x)\), \(B(x)\), the EGF of the combined structure is

\[
\boxed{A(x)B(x)}.
\]

To see why, let \(a_k\) be the number of structures of type \(A\) on \(k\) labels and \(b_{n-k}\) be the number of structures of type \(B\) on \(n-k\) labels. We choose \(k\) out of \(n\) labels for component \(A\), then build both structures. The number of ways is

\[
c_n=\sum_{k=0}^{n}\binom nk a_kb_{n-k}.
\]

When multiplying two EGFs, we obtain precisely this convolution with binomial coefficients:

\[
\begin{aligned}
A(x)B(x)
&=\left(\sum_{k\ge0}a_k\frac{x^k}{k!}\right)
\left(\sum_{j\ge0}b_j\frac{x^j}{j!}\right)\\
&=\sum_{n\ge0}\left(
\sum_{k=0}^{n}\binom nk a_kb_{n-k}
\right)\frac{x^n}{n!}.
\end{aligned}
\]

For example, a labeled object consisting of a permutation on a subset and a cycle on the remaining labels is counted by the product of the EGF of permutations and cycles, provided the two component roles are clearly defined.

### 4.3. Unordered set of components

Suppose each object is an unordered set of components of type \(A\), each component is non-empty, and the components use disjoint label sets. If \(A(x)\) is the EGF of one component, the EGF of a set of components is

\[
\boxed{\exp(A(x))}.
\]

The expansion

\[
\exp(A(x))=1+A(x)+\frac{A(x)^2}{2!}
+\frac{A(x)^3}{3!}+\cdots
\]

shows that we choose 0, 1, 2, 3, ... components in turn. Dividing by \(r!\) removes the ordering of the \(r\) components. Labels are still partitioned among the components according to the EGF multiplication rule.

The condition that each component is non-empty ensures a label set cannot be split into infinitely many empty components. In practice, we usually check \(A(0)=0\) before using this formula.

### 4.4. Component with one marked label

If a structure has \(a_n\) ways to be formed on a set of \(n\) labels and we also choose one label among those \(n\) labels to mark, the number of marked structures is \(n a_n\). The EGF of the class of structures with one marked label is

\[
\boxed{xA'(x)}.
\]

Indeed,

\[
xA'(x)=\sum_{n\ge1}n a_n\frac{x^n}{n!}.
\]

This marking operation is useful when analyzing a structure around a chosen element, such as a root vertex in a labeled tree or a chosen task in a system.

The derivative \(A'(x)\) has a slightly different meaning: its coefficient \(a_{n+1}\) counts structures on \(n+1\) labels when a fixed label is reserved as a special label. One must distinguish a fixed special label from arbitrarily choosing one of \(n\) labels; only the latter has factor \(n\) and corresponds to \(xA'(x)\).

### 4.5. Substitution: replacing each label with a labeled structure

Suppose a structure of type \(F\) has positions or subcomponents, and each position is replaced by a structure of type \(G\). The \(G\) structures use non-empty, disjoint label sets. If the EGFs of the two classes are \(F(x)\), \(G(x)\), the EGF of the substituted structure is

\[
\boxed{F(G(x))},
\]

with the condition \(G(0)=0\) so that each position is replaced by a structure with at least one label.

This is labeled composition. It often appears in hierarchical structures: a high-level object contains multiple subgroups, each subgroup in turn built from its own labels.

## 5. Analyzing structures by decomposing into connected components

An important application of EGFs is counting structures uniquely decomposed into a set of connected components. If \(C(x)\) is the EGF of a connected component, the EGF of the entire structure is

\[
\boxed{G(x)=\exp(C(x))}.
\]

This is the *exponential formula*. Each object is viewed as an unordered set of connected components, with components having disjoint label sets.

### Example: Decomposing permutations into cycles

Every permutation decomposes uniquely into disjoint cycles. The EGF of one cycle is

\[
C(x)=\log\frac{1}{1-x}.
\]

By the exponential formula, the EGF of a set of cycles is

\[
G(x)=\exp\left(\log\frac{1}{1-x}\right)
=\frac{1}{1-x}.
\]

The coefficient of \(x^n/n!\) is \(n!\), equal to the number of permutations of \(n\) labels. This reasoning shows why decomposing into cycles leads to the generating function of permutations.

### Example: Labeled graphs

A simple labeled graph with \(n\) vertices has \(\binom n2\) pairs of vertices that can have an edge. Each pair either has an edge or does not, so the number of graphs is

\[
g_n=2^{\binom n2}.
\]

Let \(c_n\) be the number of connected labeled graphs on \(n\) vertices. Every graph decomposes uniquely into a set of connected components, so if

\[
G(x)=\sum_{n\ge0}2^{\binom n2}\frac{x^n}{n!},
\qquad
C(x)=\sum_{n\ge1}c_n\frac{x^n}{n!},
\]

we have

\[
G(x)=\exp(C(x)).
\]

We can derive a recurrence to compute \(c_n\). Consider the connected component containing the vertex labeled 1. If this component has \(k\) vertices, we choose \(k-1\) more vertices from the remaining \(n-1\) vertices, form a connected graph on \(k\) vertices, and then form an arbitrary graph on the remaining \(n-k\) vertices. Therefore

\[
2^{\binom n2}
=\sum_{k=1}^{n}\binom{n-1}{k-1}c_k
2^{\binom{n-k}{2}},
\]

with the convention \(2^{\binom02}=1\). Separating the \(k=n\) term, we obtain

\[
\boxed{
c_n=2^{\binom n2}
-\sum_{k=1}^{n-1}\binom{n-1}{k-1}c_k
2^{\binom{n-k}{2}}
}.
\]

This recurrence allows computing the number of connected graphs sequentially from the total number of simple graphs. It also illustrates how EGF turns a structural decomposition into an algebraic relation.

## 6. Workflow for building an EGF for a problem

When solving a counting problem for labeled objects, proceed step by step:

1. **Identify the labels.** Clearly state what the \(n\)-element label set is and when two structures are considered different.
2. **Define \(a_n\).** \(a_n\) must count the number of structures on a fixed label set of \(n\) elements, such as \([n]\).
3. **Write the EGF.** Use \(A(x)=\sum a_nx^n/n!\). Check small cases to determine the first terms.
4. **Decompose the structure.** Find whether the object is a disjoint union, a product of components on disjoint labels, a set of components, or a substitution.
5. **Convert the decomposition into operations.** Use addition, multiplication, exponential, or composition corresponding to the identified assembly.
6. **Extract coefficients.** If \(A(x)\) is the final EGF, the desired result is \(a_n=n![x^n]A(x)\).
7. **Check with small cases.** List directly for \(n=0,1,2\) or \(n=3\) if possible, then compare with the first coefficients of the EGF.

## 7. Common mistakes

- **Forgetting the factorial.** If \(A(x)=\sum a_nx^n/n!\), the count is \(n!\) times the coefficient of \(x^n\), not the coefficient itself.
- **Using EGF for an unlabeled problem.** One must determine whether relabeling creates a different object. For identical items or configurations not distinguishing labels, OGF may be more suitable.
- **Multiplying EGFs when components share labels.** Multiplication represents partitioning a label set into disjoint parts. If components can share a label, a different model is needed.
- **Forgetting order or symmetry.** One must determine whether components are ordered or not. The formula \(\exp(A(x))\) is for an unordered set of components; an ordered sequence requires a different construction.
- **Using the exponential when empty components are allowed arbitrarily.** One must check the condition \(A(0)=0\) in forming a set of components to avoid adding empty components without limit.
- **Substituting functions without checking structure.** \(F(G(x))\) is only suitable when each position of the outer structure is replaced by an inner structure on non-empty, disjoint label sets.

## 8. Self-check exercises

**Exercise 1.** How is the number of permutations of 5 distinct labels derived from the EGF \(A(x)=1/(1-x)\)?

We have

\[
\frac{1}{1-x}=\sum_{n\ge0}x^n
=\sum_{n\ge0}n!\frac{x^n}{n!}.
\]

Therefore \(a_5=5!=120\).

**Exercise 2.** How many ways are there to partition the set \(\{1,2,3\}\) into non-empty blocks?

The EGF is \(P(x)=\exp(e^x-1)\). The coefficient of \(x^3/3!\) is the Bell number \(B_3\). Listing by number of blocks: there is 1 partition with one block, 3 partitions with two blocks, and 1 partition with three blocks. In total \(B_3=1+3+1=5\).

**Exercise 3.** How many different cycles are there on 4 distinct labels?

The EGF of one cycle is \(C(x)=\log(1/(1-x))=\sum_{n\ge1}x^n/n\). The coefficient of \(x^4/4!\) is \(1/4\), so the number of cycles is \(4!\cdot(1/4)=6\), also equal to \((4-1)!\).

These exercises test three basic operations: extracting coefficients from an EGF, recognizing a set-of-blocks structure, and counting a labeled component. When applying to a new problem, accurately describing how labels are partitioned among components is the decisive step in choosing the appropriate generating function operation.

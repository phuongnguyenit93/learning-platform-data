# Chains, antichains, and incomparable elements

In **Computer Science Mathematical Foundations**, partial orders help describe situations where not every pair of objects can be compared. Two tasks may have a before–after dependency relation, while two other tasks are independent of each other; two sets may contain each other, or neither set may contain the other. The concepts of **chain**, **antichain**, and **incomparable elements** help analyze that structure.

This lesson examines partially ordered sets, how to identify comparable and incomparable elements, how to form chains and antichains, along with the concepts of height and width of a finite poset. We also distinguish maximal chains/antichains from maximum-size chains/antichains, explore Dilworth's and Mirsky's theorems at a practical level, and apply them to task dependencies and data models.

## 1. Review of partial order relations

A **partial order** on a set \(P\) is a relation \(\preceq\) satisfying three properties:

1. **Reflexivity:** for all \(x\in P\), \(x\preceq x\).
2. **Antisymmetry:** if \(x\preceq y\) and \(y\preceq x\), then \(x=y\).
3. **Transitivity:** if \(x\preceq y\) and \(y\preceq z\), then \(x\preceq z\).

The pair \((P,\preceq)\) is called a **partially ordered set** (abbreviated as poset).

The word “partial” means the relation does not necessarily compare every pair of elements. This differs from a total order, in which every pair \(x,y\) satisfies \(x\preceq y\) or \(y\preceq x\).

### Example: inclusion relation

Consider the power set of \(U=\{1,2,3\}\):

\[
P=\mathcal{P}(U)
\]

with the order relation being the inclusion relation \(\subseteq\). For two subsets \(A,B\), we have \(A\preceq B\) when \(A\subseteq B\).

This relation is a partial order:

- Every subset is a subset of itself.
- If \(A\subseteq B\) and \(B\subseteq A\), then \(A=B\).
- If \(A\subseteq B\) and \(B\subseteq C\), then \(A\subseteq C\).

However, not every two subsets are comparable. For instance, \(\{1\}\) and \(\{2\}\) do not contain each other. This is a pair of incomparable elements.

### Example: divisibility relation

Consider the set of positive divisors of 6:

\[
D=\{1,2,3,6\}.
\]

Define \(a\preceq b\) when \(a\) is a divisor of \(b\), meaning \(b\) is divisible by \(a\), denoted \(a\mid b\). The divisibility relation is a partial order on positive integers:

- \(a\mid a\).
- If \(a\mid b\) and \(b\mid a\), with positive \(a,b\), then \(a=b\).
- If \(a\mid b\) and \(b\mid c\), then \(a\mid c\).

In the set \(D\), we have \(1\preceq 2\preceq 6\) and \(1\preceq 3\preceq 6\), but 2 and 3 are incomparable because \(2\nmid3\) and \(3\nmid2\).

## 2. Comparable and incomparable elements

For two elements \(x,y\in P\):

- \(x\) and \(y\) are **comparable** if \(x\preceq y\) or \(y\preceq x\).
- \(x\) and \(y\) are **incomparable** if both conditions are false.

The commonly used notation for the incomparability relation is:

\[
x\parallel y.
\]

By reflexivity, every element is always comparable to itself. When saying two distinct elements are incomparable, we are considering \(x\ne y\), \(x\npreceq y\), and \(y\npreceq x\).

Being incomparable does not mean that two elements are unrelated in every sense. It only states that the order relation under consideration does not determine which element comes before or is smaller than the other.

### Example in the inclusion relation

With \(P=\mathcal{P}(\{1,2,3\})\):

\[
\{1\}\parallel\{2\},
\]

because neither set is a subset of the other.

Meanwhile:

\[
\{1\}\subseteq\{1,2\},
\]

so these two elements are comparable.

A pair may be incomparable under the inclusion relation yet comparable under another relation, such as under a separately defined lexicographic order. Comparability always depends on the order relation being used.

## 3. Chains

A subset \(C\subseteq P\) is called a **chain** if every pair of elements in \(C\) is comparable. In other words, the partial order on \(P\) when restricted to \(C\) becomes a total order.

For all \(x,y\in C\), we have:

\[
x\preceq y\quad\text{or}\quad y\preceq x.
\]

If the distinct elements of a chain are arranged in order, we can write:

\[
c_1\prec c_2\prec\cdots\prec c_k,
\]

where \(\prec\) is the strict order corresponding to \(\preceq\).

### Example of a chain in a power set

With \(U=\{1,2,3\}\), consider:

\[
C=\{\varnothing,\{1\},\{1,2\},\{1,2,3\}\}.
\]

We have:

\[
\varnothing\subsetneq\{1\}
\subsetneq\{1,2\}
\subsetneq\{1,2,3\}.
\]

Every pair of sets in \(C\) is comparable via the inclusion relation, so \(C\) is a chain.

A chain does not necessarily contain all elements of the poset. It is simply a subset whose elements can be arranged into a linear order.

### Example of a chain in the divisibility relation

With \(D=\{1,2,3,6\}\), the set:

\[
C=\{1,2,6\}
\]

is a chain because \(1\mid2\), \(2\mid6\), and by transitivity \(1\mid6\).

The set \(\{1,3,6\}\) is also a chain. However, \(\{1,2,3,6\}\) is not a chain because 2 and 3 are incomparable.

## 4. Antichains

A subset \(A\subseteq P\) is called an **antichain** if every pair of distinct elements in \(A\) is incomparable.

For all \(x,y\in A\) with \(x\ne y\):

\[
x\parallel y.
\]

An antichain represents a group of elements that have no before–after or inclusion relation under the order under consideration.

### Example of an antichain in a power set

With \(U=\{1,2,3\}\), the set:

\[
A=\{\{1\},\{2\},\{3\}\}
\]

is an antichain under the inclusion relation. None of the three singleton sets is a subset of another.

The set:

\[
B=\{\{1,2\},\{1,3\},\{2,3\}\}
\]

is also an antichain. All three sets have two elements and none contains another.

Conversely, the set \(\{\{1\},\{1,2\}\}\) is not an antichain because \(\{1\}\subseteq\{1,2\}\).

### Example of an antichain in the divisibility relation

In \(D=\{1,2,3,6\}\), the set:

\[
A=\{2,3\}
\]

is an antichain because \(2\nmid3\) and \(3\nmid2\).

An antichain can have a single element. A singleton set is always an antichain because there is no pair of distinct elements to check.

## 5. Hasse diagram representation: seeing chains and antichains

A **Hasse diagram** represents a poset using vertices and covering edges. If \(x\prec y\) and there is no element \(z\) lying between them in the order, we draw an edge from \(x\) up to \(y\). Self-loops and edges inferable from transitivity are usually omitted to keep the diagram compact.

For the positive divisors of 6 under divisibility, the Hasse diagram is:

```mermaid
flowchart BT
    one["1"] --> two["2"]
    one --> three["3"]
    two --> six["6"]
    three --> six
```

In the diagram:

- \(\{1,2,6\}\) is a chain.
- \(\{1,3,6\}\) is also a chain.
- \(\{2,3\}\) is an antichain.
- Vertices 2 and 3 have no upward path from one to the other, so they are incomparable.

In a Hasse diagram, if there is an upward path from \(x\) to \(y\), then \(x\preceq y\). If there is no path in either direction between two distinct vertices, they are incomparable. Keep in mind that a chain may skip intermediate vertices; the elements in a chain only need to be comparable, not necessarily connected directly by Hasse edges.

## 6. Maximal chains and maximum chains

These two concepts are easy to confuse:

- A **maximal chain** is a chain to which no other element of \(P\) can be added while preserving the chain property.
- A **maximum chain** is a chain with the largest number of elements among all chains of the poset.

Every maximum chain is a maximal chain, but a maximal chain is not necessarily a maximum chain.

### Example

Consider the poset \(P=\{a,b,c\}\), where \(a\prec b\), while \(c\) is incomparable with \(a\) and \(b\).

- The chain \(\{a,b\}\) is a maximum chain because it has 2 elements.
- The chain \(\{c\}\) is a maximal chain: neither \(a\) nor \(b\) can be added because they are incomparable with \(c\).
- However, \(\{c\}\) is not a maximum chain because it has size 1, smaller than the chain \(\{a,b\}\).

Thus, “maximal” describes the inability to extend further under set inclusion, whereas “maximum” describes optimal size across the entire poset.

## 7. Maximal antichains and maximum antichains

Similarly, we distinguish:

- **Maximal antichain:** no element of \(P\) can be added while preserving the antichain property.
- **Maximum antichain:** an antichain with the largest number of elements in the poset.

A maximum antichain is always maximal, but a maximal antichain can be smaller than a maximum antichain.

### Example

Consider the poset \(Q=\{a,b,t\}\), where \(a\) and \(b\) are incomparable, while \(a\prec t\) and \(b\prec t\).

- \(\{a,b\}\) is an antichain with 2 elements and is a maximum antichain.
- \(\{t\}\) is a maximal antichain because \(t\) is comparable with both \(a\) and \(b\), so no element can be added.
- \(\{t\}\) is not a maximum antichain because it has only one element.

When a problem asks for “a maximal antichain”, one must not automatically interpret it as “the antichain with the most elements”.

## 8. Height and width of a finite poset

For a finite poset \(P\):

- The **height**, denoted \(h(P)\), is the number of elements in a maximum chain.
- The **width**, denoted \(w(P)\), is the number of elements in a maximum antichain.

In this lesson, we measure chain length by the **number of elements**, not the number of edges. Some texts use a different convention, so when reading results one should check the definition.

For the poset of divisors of 6 under divisibility:

\[
D=\{1,2,3,6\},
\]

a maximum chain can be \(\{1,2,6\}\), consisting of 3 elements, so:

\[
h(D)=3.
\]

The maximum antichain is \(\{2,3\}\), consisting of 2 elements, so:

\[
w(D)=2.
\]

Height indicates the longest dependency chain; width indicates the largest number of elements that can simultaneously belong to an antichain.

### Simple bounds on poset size

If \(P\) is finite, all elements of a maximum chain and a maximum antichain belong to \(P\). Therefore:

\[
h(P)\leq |P|,\qquad w(P)\leq |P|.
\]

In addition, a chain has at most one element belonging to an antichain, because any two elements in a chain are comparable, whereas any two distinct elements in an antichain must be incomparable. Hence:

\[
|C\cap A|\leq1
\]

for every chain \(C\) and antichain \(A\).

## 9. Partitioning into chains and Dilworth's theorem

A **chain partition** of a poset \(P\) is a way to divide all elements of \(P\) into pairwise disjoint chains. Each element must appear in exactly one chain.

**Dilworth's theorem** states: for every finite poset, the minimum number of chains needed to partition \(P\) equals the width of \(P\).

If \(w(P)\) is the width, then:

\[
\text{minimum number of chains in a partition}=w(P).
\]

Intuitive meaning: if there is an antichain of \(w\) elements, no single chain can contain two elements from that antichain. Thus at least \(w\) chains are needed to cover the entire poset. Dilworth's theorem guarantees that it can be partitioned into that exact number of chains.

### Example with the divisors of 6

For \(D=\{1,2,3,6\}\), the width is 2 because the maximum antichain \(\{2,3\}\) has two elements.

We have a partition into two chains:

\[
C_1=\{1,2,6\},\qquad C_2=\{3\}.
\]

The two chains are disjoint and their union is \(D\). Only one chain cannot be used because 2 and 3 are incomparable. Therefore the minimum number of chains is 2, equal to the width.

## 10. Partitioning into antichains and Mirsky's theorem

Similarly, an **antichain partition** divides all elements of a poset into pairwise disjoint antichains.

**Mirsky's theorem** states: for every finite poset, the minimum number of antichains needed to partition \(P\) equals the height of \(P\).

If \(h(P)\) is the height, then:

\[
\text{minimum number of antichains in a partition}=h(P).
\]

The structural reason is that a maximum chain with \(h(P)\) elements cannot have two elements lying in the same antichain. Thus at least \(h(P)\) antichains are needed. The theorem guarantees the existence of a partition achieving that exact bound.

For the divisors of 6, the height is 3. We can partition into:

\[
A_1=\{1\},\qquad A_2=\{2,3\},\qquad A_3=\{6\}.
\]

Each group is an antichain and the three groups cover all of \(D\). Thus exactly 3 antichains are needed, equal to the height of the poset.

## 11. Antichains in the power set and Sperner's theorem

An important example is the power set poset of an \(n\)-element set, under the inclusion relation. Subsets with the same number of elements form an antichain: if \(A\) and \(B\) are distinct yet \(|A|=|B|\), then neither \(A\subseteq B\) nor \(B\subseteq A\) can hold.

The collection of all subsets with exactly \(k\) elements has size:

\[
\binom{n}{k}.
\]

**Sperner's theorem** states that the maximum antichain in the power set poset of \(n\) elements has size:

\[
\max_{0\leq k\leq n}\binom{n}{k}
=\binom{n}{\lfloor n/2\rfloor}.
\]

In other words, the level consisting of subsets of size near \(n/2\) produces a maximum antichain.

### Example with a three-element set

With \(U=\{1,2,3\}\), the subsets with exactly one element are:

\[
A_1=\{\{1\},\{2\},\{3\}\}.
\]

This is an antichain with 3 elements. The subsets with exactly two elements also form an antichain:

\[
A_2=\{\{1,2\},\{1,3\},\{2,3\}\}.
\]

Sperner's theorem gives the size of the maximum antichain as:

\[
\binom{3}{\lfloor3/2\rfloor}
=\binom{3}{1}=3.
\]

This example illustrates how counting subsets combined with the inclusion relation finds a maximum antichain.

## 12. Applications in computer science

Chains and antichains help analyze partially ordered structures, especially dependency relations and parallelism.

### Dependency task scheduling

Suppose a project has tasks and a relation \(a\preceq b\) meaning task \(a\) must finish before or no later than task \(b\). Tasks lying on the same chain form an ordered dependency chain. Tasks in an antichain do not depend on each other under the relation under consideration.

For example, if:

\[
Build\prec Test\prec Deploy
\]

then the three tasks form a chain. If two tasks GenerateDocs and RunStaticAnalysis have no dependency relation in either direction, they can belong to the same antichain.

An antichain represents tasks that have no order constraint with one another. That creates the possibility of parallel execution, though it does not yet guarantee they actually run concurrently: resources, worker limits, shared locks, or other constraints can still prevent parallel execution.

If all tasks have equal duration and sufficient resources, the height of the dependency poset is a lower bound on the number of sequential rounds needed. In this ideal model, one can schedule by order layers to achieve a number of rounds equal to the height. If durations differ or resources are limited, height remains a useful structural piece of information but is not enough to determine the optimal completion time.

### Versions and configurations under inclusion

Consider the sets of enabled features of a product. The order relation is inclusion: configuration \(A\preceq B\) when every feature enabled in \(A\) is also enabled in \(B\).

The two configurations \(\{search\}\) and \(\{export\}\) are incomparable because each configuration has a feature that the other lacks. They form an antichain. The configurations \(\{search\}\) and \(\{search,export\}\) are comparable because the first is a subset of the second.

This perspective is useful when analyzing configuration sets, access permissions, feature sets, or attribute sets accumulated across versions.

### Analyzing the degree of parallelism

Width indicates the largest size of a group of tasks that are pairwise independent under the modeled order relation. It can suggest the potential degree of parallelism. To translate into the required number of workers or actual execution time, task durations and resource limits still need to be considered.

## 13. How to check a chain or antichain

For a finite poset given by a relation or a Hasse diagram, one can check via the procedure:

1. **Identify the order relation.** Explicitly note the symbol and meaning of \(x\preceq y\).
2. **List comparable pairs.** Use direct relations and transitivity to find every ordered pair.
3. **Check chain.** For each pair of distinct elements in the candidate set, there must be one comparison direction.
4. **Check antichain.** For each pair of distinct elements, both comparison directions must be false.
5. **Find maximal or maximum.** To check maximal, see whether any element can be added; to check maximum, compare size against every other chain or antichain.
6. **Compute height and width.** Find the largest sizes of a chain and an antichain, respectively.

If the poset is given by a relation matrix, ensure the matrix represents the full transitive order or compute the transitive closure before concluding two elements are incomparable. In a Hasse diagram, an upward path indicates comparability; no path between two distinct vertices in either direction indicates they are incomparable.

## 14. Common confusions

| Confusion | Accurate understanding |
|---|---|
| Assuming every pair of elements in a poset is comparable | That is a property of a total order; a poset only requires a partial order. |
| Thinking incomparable elements are two equal elements | For two distinct elements, incomparable means there is no relation in either direction. |
| Viewing a chain as a path consisting only of Hasse edges | Elements of a chain only need to be comparable; there may be intermediate elements not in the chain. |
| Thinking an antichain is a chain in reverse order | An antichain requires every pair of distinct elements to be incomparable. |
| Equating maximal with maximum | Maximal means cannot be extended; maximum means having the globally optimal size. |
| Assuming all tasks in an antichain definitely run concurrently | An antichain only indicates no order dependency in the model; resources and other constraints can still limit parallelism. |
| Counting height by number of edges instead of number of elements | In this lesson, height is the number of elements in a maximum chain; always state the convention clearly. |
| Applying Dilworth's theorem to infinite posets without checking hypotheses | The statements in this lesson apply to finite posets; infinite cases require appropriate conditions and theorem forms. |

## 15. Self-check

**Question 1.** In the poset of positive divisors of 6 under divisibility, are 2 and 3 comparable?

**Hint:** No. \(2\nmid3\) and \(3\nmid2\), so \(2\parallel3\).

**Question 2.** With the inclusion relation on \(\mathcal{P}(\{1,2,3\})\), is the set \(\{\{1\},\{2\},\{3\}\}\) a chain or an antichain?

**Hint:** It is an antichain because no singleton set is a subset of another singleton set.

**Question 3.** Is a maximal chain necessarily a maximum chain?

**Hint:** No. A maximal chain cannot have elements added; a maximum chain has the largest size across the entire poset.

**Question 4.** In the poset of divisors of 6, what are the height and width respectively?

**Hint:** A maximum chain such as \(\{1,2,6\}\) has 3 elements; the maximum antichain \(\{2,3\}\) has 2 elements. Thus \(h=3\), \(w=2\).

**Question 5.** What quantity does Dilworth's theorem relate width to?

**Hint:** Width equals the minimum number of chains needed to partition a finite poset.

**Question 6.** In a task dependency model, do two incomparable tasks necessarily run concurrently?

**Hint:** No. They are not order-constrained in the model, yet durations, resources, and constraints outside the model can still prevent concurrent execution.

## 16. Connection to upcoming topics

Chains and antichains show that a partial order can contain both dependency relations and pairs of elements with no relative order. Height measures the longest chain; width measures the largest antichain. Dilworth's and Mirsky's theorems relate these two quantities to partitioning a poset into simpler structured groups.

In computer science, these concepts support modeling task dependencies, analyzing parallelism, organizing configurations, and understanding inclusion structures. When solving a problem, always identify the order relation first; only then conclude whether two elements are comparable, whether a set is a chain or an antichain, and the maximum sizes of those structures.

# Strict orders and non-strict orders

When ordering objects, we often need to distinguish two situations: one object precedes another, or one object precedes or equals the other. These two ways of comparing correspond to a **strict order** and a **non-strict order**.

On integers, the relation \(<\) is a strict order, while \(\leq\) is a non-strict order. On sets, the proper inclusion relation \(\subsetneq\) is a strict order, while inclusion \(\subseteq\) is a non-strict order. The two forms can be converted back and forth by adding or removing the self-related pairs \((a,a)\).

In computer science, this distinction helps model dependency orders, build priority orders, sort data with duplicate keys, represent relations via Hasse diagrams, and prove correctness of algorithms on ordered structures.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After this lesson, the learner can:

- Distinguish strict orders and non-strict orders through axioms and examples.
- Recognize partial orders, total orders, strict orders, and non-strict orders.
- Convert between the two order forms on the same set.
- Prove reflexivity, irreflexivity, antisymmetry, asymmetry, and transitivity.
- Read order relations via Hasse diagrams and covering relations.
- Relate strict orders to dependency orders, topological sorting, and data comparison.

## 1. Non-strict order relations

A **non-strict partial order** on a set \(A\) is a relation \(\preceq\) satisfying three properties:

1. **Reflexivity:** \(a\preceq a\) for all \(a\in A\).
2. **Antisymmetry:** if \(a\preceq b\) and \(b\preceq a\), then \(a=b\).
3. **Transitivity:** if \(a\preceq b\) and \(b\preceq c\), then \(a\preceq c\).

The symbol \(\preceq\) is used to emphasize that this is an abstract order relation; on real numbers, we usually use \(\leq\).

### 1.1. Meaning of the three properties

- Reflexivity allows each element to be compared with itself.
- Antisymmetry prevents two distinct elements from preceding each other in both directions.
- Transitivity allows inferring an indirect relation from two consecutive relations.

For example, the relation \(\leq\) on \(\mathbb{Z}\) is a non-strict partial order:

- \(a\leq a\).
- If \(a\leq b\) and \(b\leq a\), then \(a=b\).
- If \(a\leq b\) and \(b\leq c\), then \(a\leq c\).

### 1.2. Total orders and partial orders

A partial order is a **total order** if every pair of elements is comparable:

\[
\forall a,b\in A,\quad a\preceq b\lor b\preceq a.
\]

If there exists at least one incomparable pair, that order is partial but not total.

Examples:

- \((\mathbb{Z},\leq)\) is a total order.
- \((\mathcal{P}(U),\subseteq)\) is a partial order. With \(U=\{1,2\}\), the two sets \(\{1\}\) and \(\{2\}\) do not contain each other, so they are incomparable under \(\subseteq\).

Totality and strictness are two different aspects. “Total” refers to the ability to compare every pair; “non-strict” refers to whether the relation contains self-related pairs.

## 2. Strict order relations

A relation \(\prec\) on a set \(A\) is a **strict partial order** if:

1. **Irreflexivity:** no element is related to itself:
   \[
   \forall a\in A,\quad \neg(a\prec a).
   \]
2. **Transitivity:**
   \[
   a\prec b\land b\prec c\Rightarrow a\prec c.
   \]

A relation that is both irreflexive and transitive automatically has **asymmetry**:

\[
a\prec b\Rightarrow\neg(b\prec a).
\]

Indeed, if simultaneously \(a\prec b\) and \(b\prec a\), transitivity would imply \(a\prec a\), contradicting irreflexivity.

Therefore, one can use asymmetry together with transitivity to describe a strict order. The standard formulation is irreflexivity and transitivity.

### 2.1. Example on integers

The relation \(<\) on \(\mathbb{Z}\) is a strict order:

- No integer \(a\) satisfies \(a<a\).
- If \(a<b\) and \(b<c\), then \(a<c\).
- If \(a<b\), \(b<a\) cannot hold.

Example:

\[
2<5,\qquad 5<9\Rightarrow 2<9.
\]

The relation \(<\) does not contain the pair \((2,2)\), whereas the relation \(\leq\) has this pair.

### 2.2. Example on sets

On the power set \(\mathcal{P}(U)\):

- \(\subseteq\) is a non-strict order.
- \(\subsetneq\) is a strict order, meaning the first set is a proper subset of the second set.

For example:

\[
\{1\}\subsetneq\{1,2\}
\]

but:

\[
\{1,2\}\not\subsetneq\{1,2\}.
\]

The proper inclusion relation is transitive: if \(A\subsetneq B\) and \(B\subsetneq C\), then \(A\subsetneq C\).

### 2.3. Comparison table of properties

| Property | Non-strict order \(\preceq\) | Strict order \(\prec\) |
|---|---|---|
| Reflexive | Yes | Irreflexive |
| Antisymmetric | Yes | Not applicable in the same form; has asymmetry |
| Transitive | Yes | Yes |
| Asymmetric | Not necessarily | Yes |
| Pair \((a,a)\) | Always present | Never present |
| Example on integers | \(\leq\) | \(<\) |

Note: a strict order is not antisymmetric in the sense of “both directions imply equality”; it is stronger in that the relation cannot hold in both directions, even when the two elements are distinct.

## 3. Converting between strict and non-strict orders

On the same set \(A\), the two order forms can be converted using the diagonal:

\[
\Delta_A=\{(a,a)\mid a\in A\}.
\]

This is the identity relation, containing exactly the self-related pairs.

### 3.1. From non-strict order to strict order

Let \(\preceq\) be a non-strict partial order. Define the relation:

\[
\boxed{
a\prec b
\iff
a\preceq b\land a\ne b
}
\]

Equivalently, remove the diagonal pairs:

\[
\boxed{
\prec\;=\;\preceq\;\setminus\Delta_A
}
\]

The resulting relation is a strict order.

**Checking irreflexivity:** the condition \(a\ne a\) is always false, so there is no \(a\prec a\).

**Checking transitivity:** suppose \(a\prec b\) and \(b\prec c\). Then:

\[
a\preceq b,\quad b\preceq c
\]

so \(a\preceq c\). If \(a=c\), we have \(a\preceq b\) and \(b\preceq a\). By antisymmetry of \(\preceq\), it follows that \(a=b\), contradicting \(a\ne b\). Thus \(a\ne c\), i.e., \(a\prec c\).

### 3.2. From strict order to non-strict order

Let \(\prec\) be a strict partial order. Define:

\[
\boxed{
a\preceq b
\iff
(a\prec b)\lor(a=b)
}
\]

Equivalently:

\[
\boxed{
\preceq\;=\;\prec\;\cup\Delta_A
}
\]

The resulting relation is a non-strict order.

- **Reflexivity:** \(a=a\), so \(a\preceq a\).
- **Antisymmetry:** if \(a\preceq b\) and \(b\preceq a\), the case \(a\ne b\) would force \(a\prec b\) and \(b\prec a\), contradicting asymmetry of the strict order. Hence \(a=b\).
- **Transitivity:** if \(a\preceq b\) and \(b\preceq c\), the cases with equal elements yield the result directly; if both relations are strict, use transitivity of \(\prec\) to infer \(a\prec c\). In every case \(a\preceq c\).

### 3.3. The two conversions are inverses

Starting from a non-strict order \(\preceq\), removing the diagonal to get \(\prec\), then adding the diagonal back:

\[
(\preceq\setminus\Delta_A)\cup\Delta_A=\preceq.
\]

Starting from a strict order \(\prec\), adding the diagonal then removing the diagonal:

\[
(\prec\cup\Delta_A)\setminus\Delta_A=\prec.
\]

Therefore, the two representations contain the same order information; the difference lies in whether each element's relation to itself is explicitly represented or not.

## 4. Strict total orders and non-strict total orders

If a non-strict order \(\preceq\) is total, for all \(a,b\in A\), at least one of the two conditions \(a\preceq b\) or \(b\preceq a\) holds.

The corresponding strict order \(\prec\) is a **strict total order** if for any two distinct elements \(a,b\):

\[
a\ne b\Rightarrow(a\prec b\lor b\prec a).
\]

For any two elements, exactly one of three possibilities occurs:

\[
\boxed{
a\prec b,\quad a=b,\quad b\prec a
}
\]

This property is often called *trichotomy*.

On integers, \(<\) is a strict total order, while \(\leq\) is a non-strict total order.

### 4.1. Example of a strict partial order that is not total

On \(\mathcal{P}(\{1,2\})\), the relation \(\subsetneq\) is a strict order but not total:

\[
\{1\}\not\subsetneq\{2\},
\qquad
\{2\}\not\subsetneq\{1\}.
\]

The two singleton sets are incomparable. The relation \(\subsetneq\) is still transitive and irreflexive, so it remains a strict partial order.

### 4.2. Why distinguish the two types?

If data has a total order, we can arrange all elements into a single sequence from smallest to largest, with an appropriate tie-breaking rule. If data only has a partial order, there may exist many incomparable elements and no single order dictated by the original relation.

For example, two independent tasks may have no before-after dependency relation. We can still choose a specific execution order, but that choice is a linear arrangement consistent with the partial relation, rather than the original relation imposing an order between the two tasks.

## 5. Example of constructing both order forms

Given the set:

\[
A=\{1,2,3\}.
\]

Consider the non-strict relation:

\[
R_{\leq}=
\{
(1,1),(2,2),(3,3),
(1,2),(1,3),(2,3)
\}.
\]

This relation corresponds to \(\leq\) on the set \(A\). It is reflexive, antisymmetric, and transitive.

Remove the diagonal pairs:

\[
\Delta_A=\{(1,1),(2,2),(3,3)\}.
\]

We obtain the strict relation:

\[
R_{<}=
\{
(1,2),(1,3),(2,3)
\}.
\]

Conversely, if we start from \(R_<\) and add \(\Delta_A\), we recover exactly \(R_{\leq}\).

### 5.1. Example of a partial order on subsets

Given:

\[
U=\{a,b\}.
\]

The elements of \(\mathcal{P}(U)\) are:

\[
\varnothing,\{a\},\{b\},\{a,b\}.
\]

The non-strict relation \(\subseteq\) consists of:

- The self-related pairs \((X,X)\) for all four sets.
- The pairs \((\varnothing,\{a\})\), \((\varnothing,\{b\})\), \((\varnothing,\{a,b\})\).
- The pairs \((\{a\},\{a,b\})\), \((\{b\},\{a,b\})\).

Removing the four self-related pairs gives the strict relation \(\subsetneq\). The two sets \(\{a\}\) and \(\{b\}\) remain incomparable.

This example shows that converting from non-strict to strict only removes the equality relation; it does not turn a partial order into a total order.

## 6. Hasse diagrams and the covering relation

A Hasse diagram is a visual representation of a finite partially ordered set. Instead of drawing every pair in the non-strict relation or every pair in the strict relation, we only draw the **covering** relations.

For a non-strict order \(\preceq\), an element \(y\) **covers** \(x\) if:

\[
x\prec y
\]

and there does not exist \(z\) such that:

\[
x\prec z\prec y.
\]

When drawing a Hasse diagram:

- Place smaller elements at the bottom and larger elements at the top.
- Connect two elements if the upper element covers the lower element.
- Omit reflexive loops.
- Omit edges inferred from transitivity.

### 6.1. Divisibility relation example

Consider the set:

\[
A=\{1,2,3,4,6,12\}
\]

with the non-strict order being the divisibility relation:

\[
a\preceq b\iff a\mid b.
\]

For example, \(1\mid2\), \(2\mid4\), \(3\mid12\), \(4\mid12\). This relation is reflexive, antisymmetric, and transitive on positive integers, but not total: 2 and 3 do not divide each other.

The covering pairs are:

\[
\begin{aligned}
&1\prec 2,\quad 1\prec3,\\
&2\prec4,\quad 2\prec6,\\
&3\prec6,\\
&4\prec12,\quad 6\prec12.
\end{aligned}
\]

The Hasse diagram can be represented in layers:

~~~mermaid
graph BT
  1 --> 2
  1 --> 3
  2 --> 4
  2 --> 6
  3 --> 6
  4 --> 12
  6 --> 12
~~~

The diagram only draws covering relations. For instance, \(1\mid4\) still holds, but no direct edge from 1 to 4 is needed because the path \(1\to2\to4\) already exists.

### 6.2. How the covering relation relates to the strict order

Every edge in a Hasse diagram represents a pair belonging to the strict order, but not every pair of the strict order is drawn as an edge. The remaining pairs are inferred by transitivity.

Therefore, a Hasse diagram is a compact representation of a partial order; it does not change the order relation being described.

## 7. Lexicographic order on data tuples

The *lexicographic order* extends dictionary sorting to tuples with multiple components. We compare the first differing component.

Suppose the components are taken from a totally ordered set. For two distinct tuples:

\[
x=(x_1,\ldots,x_n),\qquad
y=(y_1,\ldots,y_n),
\]

let \(k\) be the smallest index such that \(x_k\ne y_k\). We define:

\[
x\prec_{\mathrm{lex}}y
\iff x_k\prec y_k.
\]

If two tuples are equal at every position, they are equal. Adding the equality case yields the non-strict lexicographic order.

### 7.1. Example

Consider the tuples:

\[
(2,4),\quad(2,7),\quad(3,1).
\]

We have:

\[
(2,4)\prec_{\mathrm{lex}}(2,7)
\]

because the first component is equal, while \(4<7\) in the second component.

At the same time:

\[
(2,7)\prec_{\mathrm{lex}}(3,1)
\]

because \(2<3\) in the first differing component. The value of the second component no longer needs to be examined.

The lexicographic order on fixed-length tuples from a totally ordered set is a total order. It is commonly used to sort composite keys, coordinate pairs, version numbers, and multi-field records.

### 7.2. Comparing composite keys in programs

For example, a user record has the key \((\text{last name},\text{first name},\text{ID})\). One can sort by last name first, if the last name matches then by first name, and if it still matches then by ID.

Lexicographic order makes this rule clear and consistent. If the last key also matches, the two records can be considered equal by key; a stable sorting algorithm can preserve their original order.

## 8. Strict orders in dependency relations and graphs

In dependency models, the notation \(a\prec b\) usually means task \(a\) must occur before task \(b\).

A valid dependency relation needs to have no cycles. If there were:

\[
a\prec b,\quad b\prec c,\quad c\prec a,
\]

transitivity would lead to \(a\prec a\), contradicting irreflexivity. Therefore, a transitive strict order cannot contain cycles.

The directed graph representing direct dependencies is usually a directed acyclic graph (DAG). The transitive closure of the edge relation gives the indirect dependencies.

### 8.1. Scheduling example

Suppose there are three tasks:

- \(A\): prepare data.
- \(B\): train model.
- \(C\): evaluate model.

The dependencies:

\[
A\prec B,\qquad B\prec C.
\]

By transitivity:

\[
A\prec C.
\]

If the initial relation only records direct dependencies, the pair \(A\prec C\) is an inferred indirect relation. A strict order describes before-after constraints; it does not force two independent tasks to have an order between them.

### 8.2. Topological sorting

A **topological order** of a DAG is a total order on the vertices such that every edge \(u\to v\) is respected: \(u\) appears before \(v\).

There can exist multiple topological orders for the same DAG. For example, if \(A\prec C\) and \(B\prec C\), but there is no relation between \(A\) and \(B\), both sequences:

\[
A,B,C
\qquad\text{and}\qquad
B,A,C
\]

are valid.

A topological order is a *linear extension* of the partial order. It adds choices between incomparable elements while preserving all original constraints.

If the graph has a cycle, no topological order exists. This reflects a contradiction in the before-after constraints.

## 9. Applications in computer science

### 9.1. Sorting and comparators

When sorting data, a comparator usually answers one of three cases: the first element comes first, the second element comes first, or the two keys are equal.

A strict total order provides a clear comparison rule:

- If \(a\prec b\), place \(a\) before \(b\).
- If \(b\prec a\), place \(b\) before \(a\).
- If neither direction holds in the total order, the two keys are equal.

In practice, a comparator must be consistent and transitive. If comparison results contradict in a cycle, the sorting algorithm can produce unpredictable results or violate the library's contract.

### 9.2. Handling equal values

A non-strict order allows \(a\preceq b\) even when \(a=b\). This is useful when describing bounds and conditions that include the equality case.

For example, binary search finding the first position with key \(\geq t\) uses a non-strict condition. Finding the first element with key \(>t\) uses a strict condition. The two queries differ in whether elements equal to \(t\) are included.

### 9.3. Scheduling and dependency management

The before-after relation is a strict partial order. Irreflexivity rules out requiring a task to complete before itself; transitivity allows inferring indirect dependencies; acyclicity guarantees that a compatible execution order can be constructed.

### 9.4. Versions and composite keys

Software versions can be compared in lexicographic order if the comparison rule for each component is defined. Composite keys in databases can also use the same principle.

It is necessary to clearly specify the comparison rule for each field, especially for strings, numbers, upper/lower case, and null values. Lexicographic order only makes sense when the order of each component has already been defined.

### 9.5. Proving algorithms over orders

Many algorithms rely on a strictly decreasing quantity to prove that a process does not loop infinitely. If each step decreases an element according to a *well-founded order*, the algorithm cannot produce an infinite descending chain.

On the set of non-negative integers with the order \(<\), there is no infinite strictly decreasing sequence:

\[
n_0>n_1>n_2>\cdots\geq0.
\]

Therefore, a loop that always decreases a non-negative integer variable must terminate after finitely many steps. This is the basis for termination arguments of many algorithms.

## 10. How to check whether a relation is a strict or non-strict order

When given a relation \(R\subseteq A\times A\), check in sequence:

1. **Check reflexivity:** does every \((a,a)\) belong to \(R\)?
2. **Check irreflexivity:** does any pair \((a,a)\) belong to \(R\)?
3. **Check antisymmetry:** if \((a,b)\) and \((b,a)\) both belong to \(R\), must \(a=b\)?
4. **Check asymmetry:** if \((a,b)\in R\), is \((b,a)\notin R\) guaranteed?
5. **Check transitivity:** from \((a,b)\) and \((b,c)\), does \((a,c)\) always follow?
6. **Check totality:** for every pair of distinct elements, is there at least one comparison direction?

A reflexive, antisymmetric, and transitive relation is a non-strict partial order. An irreflexive and transitive relation is a strict partial order. If a total order is needed, comparability between every pair of distinct elements must also be checked.

### 10.1. Example of checking using sets of pairs

Given \(A=\{a,b,c\}\) and:

\[
R=\{(a,a),(b,b),(c,c),(a,b),(b,c),(a,c)\}.
\]

The relation has all three self-related pairs, has no two-way pairs between distinct elements, and is transitive. Therefore, this is a non-strict order. It is also a total order because every pair of distinct elements is comparable.

Removing the self-related pairs gives:

\[
S=\{(a,b),(b,c),(a,c)\}.
\]

The relation \(S\) is irreflexive, transitive, and asymmetric, so it is the corresponding strict total order.

### 10.2. Example of a relation that is not an order

On \(A=\{a,b\}\), consider:

\[
R=\{(a,b),(b,a)\}.
\]

This relation is not reflexive because \((a,a)\) and \((b,b)\) are missing. It is also not asymmetric because both directions \(aRb\) and \(bRa\) are present. The relation is not transitive: from \(aRb\) and \(bRa\), transitivity requires \(aRa\), but this pair does not exist. Hence \(R\) is not a strict order.

## 11. Common confusions

**Confusing strict order with total order.** Strictness refers to the absence of self-related pairs; totality refers to every pair of distinct elements being comparable.

**Assuming a strict order is not transitive.** A strict order must still be transitive. If \(a\prec b\) and \(b\prec c\), we must have \(a\prec c\).

**Assuming a non-strict order must be symmetric.** Antisymmetry does not mean symmetry. If \(a\preceq b\) and \(b\preceq a\), we conclude \(a=b\), rather than requiring every relation to have its reverse pair.

**Confusing asymmetry with antisymmetry.** Asymmetry forbids both directions from occurring together; antisymmetry allows both directions when the two elements are equal.

**Forgetting to add or remove the diagonal when converting.** From non-strict to strict, all \((a,a)\) must be removed; the reverse direction must add all these pairs.

**Assuming a partial order can always be sorted into a unique sequence.** A topological order may exist without being unique; incomparable elements can swap places.

**Confusing edges of a Hasse diagram with all pairs of the relation.** A Hasse diagram only draws covering relations; other relations are inferred via transitivity.

**Using an inconsistent comparison in a sorting algorithm.** A comparator must obey the rules of the chosen order, especially transitivity and asymmetry of the strict relation.

## 12. Self-check exercises

**Exercise 1 — Classification on integers.** On \(\mathbb{Z}\), state whether \(<\) and \(\leq\) are strict or non-strict orders. State the corresponding properties.

**Exercise 2 — Converting a relation.** Given \(A=\{1,2,3\}\) and:

\[
R_{\preceq}=
\{(1,1),(2,2),(3,3),(1,2),(1,3),(2,3)\}.
\]

Find the corresponding strict order.

**Exercise 3 — Reverse direction.** Given:

\[
R_{\prec}=\{(a,b),(b,c),(a,c)\}
\]

on \(A=\{a,b,c\}\). Construct the corresponding non-strict order.

**Exercise 4 — Subsets.** On \(\mathcal{P}(\{1,2\})\), explain why \(\subseteq\) is a non-strict order and \(\subsetneq\) is a strict order. Are the two sets \(\{1\}\) and \(\{2\}\) comparable?

**Exercise 5 — Checking a relation.** On \(A=\{a,b,c\}\), consider:

\[
R=\{(a,b),(b,c),(a,c)\}.
\]

Prove that \(R\) is a strict order. Is the relation total?

**Exercise 6 — Antisymmetry and asymmetry.** Explain the difference between the two properties using the relations \(\leq\) and \(<\) on integers.

**Exercise 7 — Covering relation.** For the set \(\{1,2,3,6\}\) under the divisibility relation, list the covering pairs and describe the Hasse diagram.

**Exercise 8 — Lexicographic order.** Compare the tuples \((2,5,1)\), \((2,5,3)\), and \((3,0,0)\) in lexicographic order.

**Exercise 9 — Task dependencies.** Given the relations \(A\prec C\), \(B\prec C\). Must tasks \(A\) and \(B\) have an order between them? List two valid topological orders.

**Exercise 10 — Termination proof.** A loop continues while \(n>0\), where \(n\) is a non-negative integer, and each iteration updates \(n:=n-1\). Explain why the loop must terminate.

**Suggested answers:**

1. \(<\) is a strict total order: irreflexive, transitive, and asymmetric. \(\leq\) is a non-strict total order: reflexive, antisymmetric, and transitive.
2. Remove the pairs \((1,1),(2,2),(3,3)\), obtaining \(\{(1,2),(1,3),(2,3)\}\).
3. Add \((a,a),(b,b),(c,c)\), obtaining \(R_{\preceq}=R_{\prec}\cup\Delta_A\).
4. Inclusion \(\subseteq\) is reflexive, antisymmetric, and transitive; proper inclusion is irreflexive and transitive. The two singleton sets are incomparable.
5. There are no self-related pairs; the relation is transitive because from \((a,b)\), \((b,c)\) we already have \((a,c)\); the relation is asymmetric. Every pair of distinct elements has one comparison direction, so this is a strict total order.
6. For \(\leq\), both directions can hold simultaneously only when the two numbers are equal, so it is antisymmetric; for \(<\), both directions cannot hold simultaneously, so it is asymmetric.
7. The covering pairs are \((1,2),(1,3),(2,6),(3,6)\). The diagram has 1 at the bottom, 2 and 3 in the middle, and 6 at the top.
8. \((2,5,1)\prec_{\mathrm{lex}}(2,5,3)\prec_{\mathrm{lex}}(3,0,0)\).
9. No. There is no dependency relation between \(A\) and \(B\); both \(A,B,C\) and \(B,A,C\) are valid topological orders.
10. The value \(n\) is a non-negative integer and decreases strictly after each iteration. No infinite strictly decreasing sequence exists in \(\mathbb{N}\), so the loop must terminate.

## 13. Learning takeaways

A non-strict order is a reflexive, antisymmetric, and transitive relation. A strict order is an irreflexive and transitive relation; asymmetry follows from these two properties. The two forms are directly related via the diagonal:

\[
a\prec b\iff a\preceq b\land a\ne b,
\]

\[
a\preceq b\iff a\prec b\lor a=b.
\]

Totality is an additional condition on the comparability of every pair of distinct elements, not the condition distinguishing strict and non-strict. Hasse diagrams represent the covering relations of a partial order; topological orders extend a partial order into a compatible total order.

In computer science, strict orders describe before-after relations, dependencies, and priority orders; non-strict orders express conditions that include the equality case. When building a model or algorithm, clearly identify the reflexivity, antisymmetry, asymmetry, transitivity, and totality required for the problem.

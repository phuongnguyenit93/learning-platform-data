# Complete lattices and set-theoretic examples

In discrete mathematics, we often compare objects using a partial order relation. For example, one set may be a subset of another, one number may be divisible by another, or one subspace may lie inside a larger subspace. For two objects, we can find a least upper bound and a greatest lower bound. A **complete lattice** extends that idea: not just two elements, but every subset has a least upper bound and a greatest lower bound.

A complete lattice is an important structure in order algebra and computer science. It appears in abstract data analysis, program semantics, fixed-point computation, state-set modeling, and information-merging operations. This lesson builds the concept from order relations, explains supremum and infimum, and then examines representative set-theoretic examples.

## 1. Review of partially ordered sets

A **partially ordered set** (abbreviated as poset) is a pair \((P,\le)\), where \(P\) is a set and the relation \(\le\) satisfies three properties:

1. **Reflexivity:** \(a\le a\) for all \(a\in P\).
2. **Antisymmetry:** if \(a\le b\) and \(b\le a\), then \(a=b\).
3. **Transitivity:** if \(a\le b\) and \(b\le c\), then \(a\le c\).

The name “partial order” emphasizes that not every pair of elements is comparable. There may exist \(a,b\in P\) such that both \(a\le b\) and \(b\le a\) are false.

**Example:** the power set \(\mathcal P(X)\) ordered by the inclusion relation \(\subseteq\). Two sets \(\{a\}\) and \(\{b\}\) are incomparable if \(a\ne b\), because neither set is a subset of the other.

A total order is a special case in which every pair of elements is comparable. A complete lattice does not require the order to be total.

## 2. Upper bounds and lower bounds of a subset

Given a poset \((P,\le)\) and a subset \(S\subseteq P\).

- An element \(u\in P\) is an **upper bound** of \(S\) if every \(s\in S\) satisfies \(s\le u\).
- An element \(l\in P\) is a **lower bound** of \(S\) if every \(s\in S\) satisfies \(l\le s\).

An upper bound or lower bound does not necessarily belong to \(S\). It only needs to belong to the poset \(P\) and satisfy the corresponding condition.

### 2.1. Least upper bound

An element \(u\in P\) is the **least upper bound** (supremum) of \(S\) if:

1. \(u\) is an upper bound of \(S\).
2. For every upper bound \(v\) of \(S\), we have \(u\le v\).

Notation:

\[
u=\sup S.
\]

The supremum is the smallest upper bound under the order of the poset. If the supremum belongs to \(S\) itself, it is also the greatest element (maximum) of \(S\). However, the supremum may not belong to \(S\).

### 2.2. Greatest lower bound

An element \(l\in P\) is the **greatest lower bound** (infimum) of \(S\) if:

1. \(l\) is a lower bound of \(S\).
2. For every lower bound \(v\) of \(S\), we have \(v\le l\).

Notation:

\[
l=\inf S.
\]

If the infimum belongs to \(S\), it is the least element (minimum) of \(S\). If not, the infimum may still exist outside \(S\).

### 2.3. Example on the number line

Consider \(S=(0,1)\) in the poset \((\mathbb R,\le)\). The upper bounds consist of all real numbers greater than or equal to 1; the least upper bound is 1. The lower bounds consist of all real numbers less than or equal to 0; the greatest lower bound is 0.

\[
\sup(0,1)=1,\qquad \inf(0,1)=0.
\]

Here 1 and 0 do not belong to the open interval \((0,1)\), so this set has no greatest or least element, even though the supremum and infimum still exist.

This helps distinguish three concepts: upper bound, greatest element, and least upper bound. A set can have many upper bounds, have no greatest element, yet still have a unique supremum.

## 3. Lattices

A poset \((L,\le)\) is called a **lattice** if for every pair \(a,b\in L\), the following two elements exist:

- **Join** \(a\vee b\): the least upper bound of the set \(\{a,b\}\).
- **Meet** \(a\wedge b\): the greatest lower bound of the set \(\{a,b\}\).

In other words:

\[
a\vee b=\sup\{a,b\},\qquad
a\wedge b=\inf\{a,b\}.
\]

A lattice guarantees that every pair of elements can be merged in the smallest way sufficient to cover both, and intersected in the largest way that still lies below both.

The join and meet operations have fundamental properties:

- **Commutativity:** \(a\vee b=b\vee a\), \(a\wedge b=b\wedge a\).
- **Associativity:** \((a\vee b)\vee c=a\vee(b\vee c)\), and similarly for meet.
- **Idempotence:** \(a\vee a=a\), \(a\wedge a=a\).
- **Absorption:** \(a\vee(a\wedge b)=a\), \(a\wedge(a\vee b)=a\).

These properties allow changing the grouping of merge operations without altering the result.

## 4. Complete lattices

A lattice \(L\) is called a **complete lattice** if for every subset \(S\subseteq L\), including the empty set, the supremum and infimum exist in \(L\).

Written in notation:

\[
\forall S\subseteq L,\quad
\sup S\in L\ \text{and}\ \inf S\in L.
\]

For an arbitrary subset, we also use the notation:

\[
\bigvee S=\sup S,\qquad
\bigwedge S=\inf S.
\]

\(\bigvee S\) is the join of all elements in \(S\), while \(\bigwedge S\) is their meet.

The important extension is: an ordinary lattice only requires join and meet for every pair; a complete lattice requires them to exist even for infinite subsets.

### 4.1. The empty set and the bottom and top elements

The condition “every subset” includes \(S=\varnothing\). Logically, every element of \(L\) is an upper bound of the empty set, because there is no element in the set to violate the upper bound condition. Similarly, every element is a lower bound of the empty set.

Therefore:

- \(\sup\varnothing\) is the least element of \(L\), called the **bottom** element, denoted \(\bot\).
- \(\inf\varnothing\) is the greatest element of \(L\), called the **top** element, denoted \(\top\).

We have:

\[
\bigvee\varnothing=\bot,\qquad
\bigwedge\varnothing=\top.
\]

Thus, every complete lattice has a bottom element and a top element. This is why the empty set must be included when defining a complete lattice.

## 5. Key example: power set lattice

Given a set \(X\). The power set \(\mathcal P(X)\) is the set of all subsets of \(X\). Consider the inclusion order:

\[
(\mathcal P(X),\subseteq).
\]

For a family of subsets \(\mathcal A\subseteq\mathcal P(X)\), we have:

\[
\bigvee\mathcal A=\bigcup_{A\in\mathcal A}A,
\]

\[
\bigwedge\mathcal A=\bigcap_{A\in\mathcal A}A.
\]

The union is the least upper bound because it contains every set in the family, and lies inside every other set that also contains the entire family. The intersection is the greatest lower bound because it lies inside every set of the family, and every other set lying below all members of the family must be a subset of the intersection.

For the empty family, use the conventions:

\[
\bigcup\varnothing=\varnothing,\qquad
\bigcap\varnothing=X.
\]

Therefore:

\[
\bot=\varnothing,\qquad \top=X.
\]

Every family of subsets of \(X\), including infinite families and the empty family, has its union and intersection belonging to \(\mathcal P(X)\). Hence \((\mathcal P(X),\subseteq)\) is a complete lattice.

### 5.1. Finite example

Given \(X=\{a,b\}\). Then:

\[
\mathcal P(X)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

Diagram of the inclusion order:

~~~text
          {a,b}
          /   \
        {a}   {b}
          \   /
            {}
~~~

In a Hasse diagram, an upward path indicates the inclusion relation. The element \(\varnothing\) is the bottom, while \(\{a,b\}=X\) is the top.

Examples:

\[
\{a\}\vee\{b\}=\{a,b\},
\qquad
\{a\}\wedge\{b\}=\varnothing.
\]

If we take the family \(\mathcal A=\{\{a\},\{a,b\}\}\), we have:

\[
\bigvee\mathcal A=\{a,b\},\qquad
\bigwedge\mathcal A=\{a\}.
\]

## 6. Complete lattice on a closed real interval

Consider \(L=[0,1]\) with the usual order \(\le\). For every subset \(S\subseteq[0,1]\):

- If \(S\ne\varnothing\), the supremum and infimum exist by the completeness of \(\mathbb R\), and still belong to \([0,1]\).
- If \(S=\varnothing\), the supremum is 0 and the infimum is 1 by the lattice convention.

Therefore \([0,1]\) is a complete lattice, with:

\[
\bot=0,\qquad\top=1.
\]

For example, with \(S=[0,1/2)\cup\{1\}\):

\[
\sup S=1,\qquad\inf S=0.
\]

The set \(\mathbb R\) with the usual order is not a complete lattice under this definition: it has no least or greatest element, so the supremum of the empty set and the infimum of the empty set do not exist in \(\mathbb R\). Furthermore, unbounded subsets also lack sufficient bounds in \(\mathbb R\).

This shows that completeness depends on both the base set and the order relation, not only on the comparison formula.

## 7. Example: positive divisors of an integer

Let \(n\) be a positive integer and \(D_n\) be the set of positive divisors of \(n\). Consider the divisibility relation:

\[
a\preceq b\iff a\mid b.
\]

This is a partial order on \(D_n\). For two divisors \(a,b\) of \(n\):

- Meet is the greatest common divisor: \(a\wedge b=\gcd(a,b)\).
- Join is the least common multiple: \(a\vee b=\operatorname{lcm}(a,b)\).

Since both the gcd and lcm of two divisors of \(n\) are still divisors of \(n\), every pair has a meet and a join. The set \(D_n\) is finite, so every finite subset has a meet and a join by combining the binary operations. The bottom element is 1, and the top element is \(n\). Therefore \(D_n\) is a complete lattice.

For a non-empty family \(S\subseteq D_n\), we have:

\[
\bigwedge S=\gcd\{s\mid s\in S\},\qquad
\bigvee S=\operatorname{lcm}\{s\mid s\in S\}.
\]

For the empty family, \(\bigvee\varnothing=1\) and \(\bigwedge\varnothing=n\), consistent with the bottom and top convention.

**Example:** \(n=12\), so \(D_{12}=\{1,2,3,4,6,12\}\). For \(S=\{2,3,4\}\):

\[
\bigwedge S=\gcd(2,3,4)=1,\qquad
\bigvee S=\operatorname{lcm}(2,3,4)=12.
\]

## 8. Complete lattice of subspaces

Let \(V\) be a vector space over a field. Consider the set of all subspaces of \(V\), ordered by the inclusion relation.

For a family of subspaces \(\mathcal U\):

- Meet is their intersection:
  \[
  \bigwedge\mathcal U=\bigcap_{U\in\mathcal U}U.
  \]
- Join is the smallest subspace containing all subspaces in the family:
  \[
  \bigvee\mathcal U=\operatorname{span}\left(\bigcup_{U\in\mathcal U}U\right).
  \]

The intersection of subspaces is still a subspace. The union of subspaces is in general not a subspace, because it may not be closed under addition; therefore one must take the span of the union to obtain the join.

For the empty family:

- The empty intersection is by convention all of \(V\), which is the top element.
- The span of the empty union is the zero space \(\{0\}\), which is the bottom element.

Since every family of subspaces has an intersection and a span of the union, the set of subspaces of \(V\) forms a complete lattice.

## 9. Product lattices

Given two complete lattices \(L_1,L_2\). On the product \(L_1\times L_2\), define the coordinatewise order:

\[
(a_1,a_2)\le(b_1,b_2)
\iff a_1\le b_1\land a_2\le b_2.
\]

For a family of pairs \(\mathcal S\subseteq L_1\times L_2\), join and meet are computed coordinatewise:

\[
\bigvee\mathcal S=
\left(
\bigvee_{(a,b)\in\mathcal S}a,\
\bigvee_{(a,b)\in\mathcal S}b
\right),
\]

\[
\bigwedge\mathcal S=
\left(
\bigwedge_{(a,b)\in\mathcal S}a,\
\bigwedge_{(a,b)\in\mathcal S}b
\right).
\]

Because each component has a supremum and an infimum, the product also has both operations for every subset. The bottom element is \((\bot_1,\bot_2)\), while the top element is \((\top_1,\top_2)\).

The result extends similarly to finite products or arbitrary products of complete lattices, with the order and join/meet operations defined coordinatewise.

## 10. Complete lattices and finite lattices

Every complete lattice is a lattice, but the converse is false for infinite lattices in general. A complete lattice requires join and meet even for infinite subsets.

A useful result is that **every finite lattice is a complete lattice**. Indeed, every subset of a finite set is finite. If the subset is non-empty, one can iteratively take the join of the elements to obtain the join of the whole set; similarly for meet. A finite lattice also has a bottom and top element, which are the meet and join of all elements, respectively. The empty set is handled using these two elements.

Conversely, an infinite lattice can lack a supremum or infimum for an infinite subset. For example, consider the rational numbers in the interval \([0,2]\) under the usual order. The set:

\[
S=\{q\in\mathbb Q\mid 0\le q\le2,\ q^2<2\}
\]

has least upper bound \(\sqrt2\) in \(\mathbb R\), yet \(\sqrt2\notin\mathbb Q\). In the poset \(\mathbb Q\cap[0,2]\), the set \(S\) has no supremum: every rational upper bound is greater than \(\sqrt2\), and by the density of \(\mathbb Q\), between \(\sqrt2\) and any rational upper bound there always exists a smaller rational upper bound. Thus there is no smallest rational upper bound, so this poset is not a complete lattice.

## 11. Properties and computation of joins and meets of families

For families of subsets \(\mathcal A,\mathcal B\) in a complete lattice:

- If \(\mathcal A\subseteq\mathcal B\), then \(\bigvee\mathcal A\le\bigvee\mathcal B\).
- If \(\mathcal A\subseteq\mathcal B\), then \(\bigwedge\mathcal B\le\bigwedge\mathcal A\).
- The join of the union of two families equals the join of their joins:
  \[
  \bigvee(\mathcal A\cup\mathcal B)
  =(\bigvee\mathcal A)\vee(\bigvee\mathcal B).
  \]
- The meet of the union of two families equals the meet of their meets:
  \[
  \bigwedge(\mathcal A\cup\mathcal B)
  =(\bigwedge\mathcal A)\wedge(\bigwedge\mathcal B).
  \]

In the power set lattice, these rules correspond to properties of set union and intersection. For instance, if \(\mathcal A\) is a family of subsets then the join of the family is the union of all members; adding a new set to the family can only make the union greater than or equal under inclusion.

One must not infer that every complete lattice is distributive. Completeness guarantees that all joins and meets exist; distributivity is an additional algebraic condition and may hold or fail depending on the lattice.

## 12. Applications in computer science

### 12.1. Abstract data analysis

In static analysis, we usually do not run the program with every concrete value. Instead, we use an abstract domain to describe information such as:

- Whether a value can be negative, zero, or positive.
- Which constants a variable can take.
- Whether an expression is definitely non-zero.
- A set of reachable states.

Abstract information items are typically ordered by level of information. A larger element can represent a broader set of concrete states or a less precise description, depending on the order convention. Join is used to merge information from multiple control branches; meet can be used to combine constraints.

For example, when two program branches reach the same point:

- The first branch states that variable \(x\) belongs to the domain \(\{1,2\}\).
- The second branch states that \(x\) belongs to the domain \(\{2,3\}\).

If the abstract domain is ordered by inclusion of the set of possible values, join is union:

\[
\{1,2\}\vee\{2,3\}=\{1,2,3\}.
\]

Union retains every possibility that could occur in either branch.

### 12.2. Fixed-point computation

A function \(F:L\rightarrow L\) has a fixed point \(x\) if:

\[
F(x)=x.
\]

The Knaster–Tarski fixed-point theorem states that every monotone function on a complete lattice has a least fixed point and a greatest fixed point. Here, monotone means:

\[
x\le y\Rightarrow F(x)\le F(y).
\]

This result is the mathematical foundation for many dataflow analyses, recursive semantics, and computing steady state sets.

In practice, one can start from the bottom element and repeatedly apply \(F\) to find a least fixed point when appropriate additional conditions hold, such as Scott continuity or properties guaranteeing that iteration reaches a limit in the domain under consideration. One must not infer that every monotone iteration on every complete lattice must stabilize after finitely many steps.

### 12.3. Merging information

A system may receive information from multiple sources. If the order represents information level and join is defined appropriately, join allows merging results without losing information that needs to be preserved. Complete lattices provide a framework for talking about merging an entire family of information, even an infinite family.

For example, in access-permission analysis, a state may describe the set of known permissions. If two branches provide two sets of permissions, their union represents all permissions that may appear in at least one branch. For a problem requiring permissions common to all branches, set intersection may be the appropriate meet. Choosing join or meet depends on the meaning of the order and the goal of the analysis.

## 13. Procedure to check whether a poset is a complete lattice

When given an ordered set \((P,\le)\), one can check in sequence:

1. **Verify partial order:** check reflexivity, antisymmetry, and transitivity.
2. **Verify lattice:** for every pair \(a,b\), find the least upper bound and greatest lower bound.
3. **Check arbitrary subsets:** check whether supremum and infimum exist for every \(S\subseteq P\), not only finite subsets.
4. **Check the empty set:** identify the bottom and top elements.
5. **Use special structure if available:** for power sets, try union and intersection; for number sets, use domain completeness; for subspaces, use intersection and span.

For finite posets, one only needs to check finite subsets and confirm the existence of bottom and top; every finite lattice is complete. For infinite posets, a separate argument is needed for infinite families.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Checking only pairwise join and meet and concluding complete lattice | Infinite subsets have not been checked | Check supremum and infimum for every subset |
| Forgetting the empty set | A complete lattice must have both bottom and top | Use \(\bigvee\varnothing=\bot\), \(\bigwedge\varnothing=\top\) |
| Confusing supremum with greatest element | The supremum may not belong to the set under consideration | Check the set-membership condition separately |
| Assuming the union of subspaces is always a subspace | Union may not be closed under addition | Take the span of the union to form the join |
| Assuming every complete lattice is distributive | Completeness does not imply distributivity | Check distributivity as a separate condition |
| Assuming every infinite poset is incomplete | An infinite poset like \([0,1]\) is still a complete lattice | Examine the specific structure and domain |
| Thinking monotone function iteration always stops after finitely many steps | A lattice can contain infinite ascending chains | Distinguish the fixed-point theorem from convergence conditions of iterative algorithms |

## 15. Self-check exercises

**Question 1.** State the definition of a complete lattice in terms of the supremum and infimum of every subset.

**Question 2.** In \((\mathcal P(X),\subseteq)\), what are the join and meet of a family of subsets? How do the two operations behave on the empty family?

**Question 3.** Why is \([0,1]\) with the usual order a complete lattice, whereas \(\mathbb R\) with the usual order is not a complete lattice under the definition that includes the empty set?

**Question 4.** Let \(D_{18}\) be the set of positive divisors of 18, ordered by divisibility. Find the join and meet of \(\{2,3,6\}\), and identify the bottom and top.

**Question 5.** For subspaces \(U,W\) of \(V\), what are the meet and join? Why is the union \(U\cup W\) in general not the join?

**Question 6.** Briefly state the Knaster–Tarski theorem and the definition of a monotone function on a lattice.

### Suggested answers

1. A poset \(L\) is a complete lattice if every \(S\subseteq L\), including \(S=\varnothing\), has \(\sup S\) and \(\inf S\) belonging to \(L\).
2. Join is union, meet is intersection. The empty union equals \(\varnothing\), and the empty intersection equals \(X\).
3. Every subset of \([0,1]\) has a supremum and infimum in the interval, with bottom 0 and top 1. \(\mathbb R\) has no least/greatest element, so it has no supremum/infimum of the empty set in \(\mathbb R\).
4. \(\gcd(2,3,6)=1\), \(\operatorname{lcm}(2,3,6)=6\). Bottom is 1, top is 18.
5. Meet is \(U\cap W\), join is \(\operatorname{span}(U\cup W)\). The union may not be closed under addition and scalar multiplication, so it is not necessarily a subspace.
6. Every monotone function from a complete lattice into itself has a least fixed point and a greatest fixed point. Monotone means \(x\le y\Rightarrow F(x)\le F(y)\).

## Conclusion

A complete lattice is a poset in which every subset has a least upper bound and a greatest lower bound. The generalized operations are join \(\bigvee\) and meet \(\bigwedge\); for the empty set, they yield the bottom element and top element, respectively. Power set lattices use union and intersection, divisor lattices use lcm and gcd, while subspace lattices use span of union and intersection. This structure provides a mathematical language for merging information, analyzing states, and studying fixed points in computer science.

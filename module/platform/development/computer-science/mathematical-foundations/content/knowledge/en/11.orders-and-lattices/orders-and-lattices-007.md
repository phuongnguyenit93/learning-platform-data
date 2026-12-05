# Lattices, joins, and meets

A set can be organized by an order relation to describe inclusion, priority, dependency, or comparability between elements. In a partially ordered set, two elements are not necessarily comparable with each other. Therefore, when considering two elements \(x,y\), we need to find elements lying above both and elements lying below both.

The **least upper bound** of \(x,y\) is called the join, denoted \(x\vee y\). The **greatest lower bound** is called the meet, denoted \(x\wedge y\). A partially ordered set is a **lattice** if every pair of elements has both a join and a meet.

The concept of a lattice generalizes the idea of union and intersection of sets. With the inclusion order, join is the union of two sets and meet is the intersection of two sets. However, in a general lattice, these two operations are determined by the order relation, not necessarily union or intersection in the usual set-theoretic sense.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, lattices provide a way to model hierarchical structures, permission sets, information, and states in algorithms. This lesson presents partial orders, upper/lower bounds, join/meet, algebraic properties, and representative examples.

## 1. Review of partially ordered sets

A **partial order** on a set \(P\), denoted \(\le\), must satisfy three properties for all \(x,y,z\in P\):

1. **Reflexivity:** \(x\le x\).
2. **Antisymmetry:** if \(x\le y\) and \(y\le x\), then \(x=y\).
3. **Transitivity:** if \(x\le y\) and \(y\le z\), then \(x\le z\).

The pair \((P,\le)\) is called a partially ordered set (abbreviated as poset).

Examples:

- Subsets of a base set, with the inclusion relation \(\subseteq\).
- Positive integers, with the divisibility relation.
- Real numbers, with the usual order \(\le\).
- Access permission states, ordered by the degree of permission inclusion.

### 1.1. Comparable and incomparable elements

In a poset, two elements \(x,y\) are **comparable** if \(x\le y\) or \(y\le x\). If both conditions are false, they are incomparable.

For example, consider subsets of \(\{1,2,3\}\) under the inclusion relation:

\[
A=\{1\},\qquad B=\{2\}
\]

We have neither \(A\subseteq B\) nor \(B\subseteq A\), so \(A,B\) are incomparable.

This differs from a total order, where every pair of elements is comparable. A partial order allows representing objects that are independent or have no direct greater-than/less-than relation.

### 1.2. Hasse diagrams

For a finite poset, a Hasse diagram helps represent the order without drawing every transitive edge:

- Each element is represented by a node.
- If \(x<y\) and there is no element \(z\) lying between \(x\) and \(y\), draw an edge from \(x\) up to \(y\).
- Edges are understood in the bottom-to-top direction.
- Do not draw reflexive loops and do not draw edges already inferred by transitivity.

For example, the following diagram has a least element \(0\), two incomparable elements \(a,b\), and a greatest element \(1\):

~~~text
       1
      / \
     a   b
      \ /
       0
~~~

We have \(0\le a\le1\) and \(0\le b\le1\), but neither \(a\le b\) nor \(b\le a\).

## 2. Upper bounds and lower bounds

Given a poset \((P,\le)\) and a subset \(S\subseteq P\).

An element \(u\in P\) is an **upper bound** of \(S\) if:

\[
\forall s\in S,\quad s\le u
\]

In other words, \(u\) lies above every element of \(S\).

An element \(l\in P\) is a **lower bound** of \(S\) if:

\[
\forall s\in S,\quad l\le s
\]

A set can have multiple upper bounds and multiple lower bounds. These bounds may also not exist in the poset under consideration.

### 2.1. Example on a Hasse diagram

Consider the poset with elements \(0,a,b,1\) as in the diagram above. For the set \(S=\{a,b\}\):

- \(1\) is an upper bound of \(S\), because \(a\le1\) and \(b\le1\).
- \(0\) is a lower bound of \(S\), because \(0\le a\) and \(0\le b\).
- \(a\) is not an upper bound of \(S\), because \(b\le a\) does not hold.
- \(b\) is not an upper bound of \(S\), because \(a\le b\) does not hold.

In this poset, \(1\) is the unique upper bound of \(\{a,b\}\), while \(0\) is the unique lower bound. In other posets, there can be multiple upper bounds or lower bounds.

### 2.2. Sets of all upper bounds and lower bounds

For \(S\subseteq P\), we can define:

\[
UB(S)=\{u\in P\mid \forall s\in S,\ s\le u\}
\]

\[
LB(S)=\{l\in P\mid \forall s\in S,\ l\le s\}
\]

Here \(UB(S)\) is the set of upper bounds and \(LB(S)\) is the set of lower bounds.

The least upper bound is an element \(j\in UB(S)\) such that:

\[
\forall u\in UB(S),\quad j\le u
\]

The greatest lower bound is an element \(m\in LB(S)\) such that:

\[
\forall l\in LB(S),\quad l\le m
\]

The words “least” and “greatest” here are understood according to the order relation \(\le\) itself, not according to an external numerical order.

## 3. Join: least upper bound

For two elements \(x,y\in P\), an element \(j\in P\) is the **join** of \(x,y\) if:

1. \(x\le j\) and \(y\le j\), i.e., \(j\) is an upper bound of both.
2. For every upper bound \(u\) of \(x,y\), we have \(j\le u\).

Notation:

\[
j=x\vee y
\]

Read as “x join y” or “the least upper bound of x and y”.

The join is the smallest upper bound under the order relation. If there are multiple upper bounds, we choose the bound lying below all remaining upper bounds.

### 3.1. Join in the diamond Hasse diagram

With the poset:

~~~text
       1
      / \
     a   b
      \ /
       0
~~~

both \(a\) and \(b\) lie below \(1\). No other element is a common upper bound of them. Therefore:

\[
a\vee b=1
\]

For the pair \(0,a\), since \(a\) is the smallest element among the common upper bounds of the two elements, we have:

\[
0\vee a=a
\]

### 3.2. Join is not just any upper bound

If \(u\) is an upper bound of \(x,y\), that is not enough to conclude \(u=x\vee y\). One must verify that \(u\) is the least upper bound.

For example, if there are two common upper bounds \(u,v\) and \(u\le v\), then \(u\) can be the join; \(v\) is merely a larger upper bound. If two upper bounds are incomparable and there is no common upper bound smaller than both, the join may not exist.

By antisymmetry, if the join exists, it is unique. Indeed, if \(j_1,j_2\) are both least upper bounds, then \(j_1\le j_2\) and \(j_2\le j_1\), so \(j_1=j_2\).

## 4. Meet: greatest lower bound

For two elements \(x,y\in P\), an element \(m\in P\) is the **meet** of \(x,y\) if:

1. \(m\le x\) and \(m\le y\), i.e., \(m\) is a lower bound of both.
2. For every lower bound \(l\) of \(x,y\), we have \(l\le m\).

Notation:

\[
m=x\wedge y
\]

Read as “x meet y” or “the greatest lower bound of x and y”.

The meet is the largest lower bound under the order relation. If there are multiple lower bounds, we choose the bound lying above all remaining lower bounds.

### 4.1. Meet in the diamond Hasse diagram

With the poset:

~~~text
       1
      / \
     a   b
      \ /
       0
~~~

the element \(0\) lies below both \(a\) and \(b\), so:

\[
a\wedge b=0
\]

For the pair \(a,1\), the meet is \(a\):

\[
a\wedge1=a
\]

### 4.2. Meet must also be the greatest lower bound

An element \(l\) is merely a lower bound if it lies below both elements. To be the meet, it must also be greater than or equal to every other common lower bound.

If there are two incomparable common lower bounds and no common lower bound lying above both, the meet does not exist. In that case the poset is not yet a lattice.

Similarly to join, meet, if it exists, is unique by antisymmetry of the order relation.

## 5. Definition of a lattice

A poset \((L,\le)\) is a **lattice** if for every pair \(x,y\in L\):

- The join \(x\vee y\), i.e., the least upper bound of the pair, exists.
- The meet \(x\wedge y\), i.e., the greatest lower bound of the pair, exists.

The existence condition can be stated explicitly: for all \(x,y\in L\), there exist \(j,m\in L\) such that:

\[
\begin{aligned}
&x\le j,\quad y\le j,\\
&\forall u\in L,\ (x\le u\land y\le u)\Rightarrow j\le u,\\
&m\le x,\quad m\le y,\\
&\forall l\in L,\ (l\le x\land l\le y)\Rightarrow l\le m.
\end{aligned}
\]

Here \(j\) is the join and \(m\) is the meet of the pair; both results must exist and belong to the set \(L\) itself.

A lattice can be finite or infinite. The order relation can be a total order or a partial order. What matters is that every pair of elements must have both join and meet operations defined.

### 5.1. Example that is a lattice

The diamond poset consisting of \(0,a,b,1\) is a lattice:

- For two comparable elements, meet is the smaller element and join is the larger element.
- For the incomparable pair \(a,b\), meet is \(0\) and join is \(1\).

Since every pair has a meet and a join, this is a lattice.

### 5.2. Example that is not a lattice

Consider the poset consisting of three elements \(0,a,b\), where \(0\le a\), \(0\le b\), and \(a,b\) are incomparable:

~~~text
     a   b
      \ /
       0
~~~

For the pair \(a,b\):

- \(0\) is a common lower bound and is the meet.
- There is no common upper bound in the poset.

Since \(a\vee b\) does not exist, this poset is not a lattice.

A poset can also fail to be a lattice because a pair has no meet. Having just one pair lack one of the two operations is enough to violate the definition.

## 6. Lattice on the set of subsets: union and intersection

A foundational example is the power set \(\mathcal{P}(U)\), consisting of all subsets of a base set \(U\), ordered by the inclusion relation \(\subseteq\).

For two subsets \(A,B\subseteq U\):

\[
A\vee B=A\cup B
\]

and:

\[
A\wedge B=A\cap B
\]

We prove this from the definition of bounds.

**Union is join.** We have \(A\subseteq A\cup B\) and \(B\subseteq A\cup B\), so the union is an upper bound. If \(X\) is any upper bound, i.e., \(A\subseteq X\) and \(B\subseteq X\), then every element of \(A\cup B\) belongs to \(X\). Hence \(A\cup B\subseteq X\). Thus \(A\cup B\) is the least upper bound.

**Intersection is meet.** We have \(A\cap B\subseteq A\) and \(A\cap B\subseteq B\), so the intersection is a lower bound. If \(Y\) is any lower bound, i.e., \(Y\subseteq A\) and \(Y\subseteq B\), then every element of \(Y\) belongs to both sets. Hence \(Y\subseteq A\cap B\). Thus \(A\cap B\) is the greatest lower bound.

For example, with:

\[
A=\{1,2\},\qquad B=\{2,3\}
\]

we have:

\[
A\vee B=A\cup B=\{1,2,3\}
\]

\[
A\wedge B=A\cap B=\{2\}
\]

Since every pair of subsets has a union and an intersection, \((\mathcal{P}(U),\subseteq)\) is a lattice.

### 6.1. Role of the empty set and base set

In the lattice \((\mathcal{P}(U),\subseteq)\):

- \(\varnothing\) is the least element because \(\varnothing\subseteq A\) for all \(A\subseteq U\).
- \(U\) is the greatest element because \(A\subseteq U\) for all \(A\subseteq U\).

Therefore:

\[
A\vee\varnothing=A,\qquad A\wedge U=A
\]

\[
A\vee U=U,\qquad A\wedge\varnothing=\varnothing
\]

These results match the identity and domination laws of set algebra.

## 7. Lattice on positive integers under divisibility

Consider the set of positive integers \(\mathbb{Z}_{>0}\) with the relation:

\[
a\le_d b\iff a\mid b
\]

The notation \(a\mid b\) means \(a\) is a divisor of \(b\) (or \(b\) is divisible by \(a\)), meaning there exists an integer \(k\) such that \(b=ak\).

This is a partial order:

- \(a\mid a\), so it is reflexive.
- If \(a\mid b\) and \(b\mid a\), with \(a,b>0\), then \(a=b\), so it is antisymmetric.
- If \(a\mid b\) and \(b\mid c\), then \(a\mid c\), so it is transitive.

In the divisibility order:

\[
a\vee b=\operatorname{lcm}(a,b)
\]

\[
a\wedge b=\gcd(a,b)
\]

Where:

- Common multiples of \(a,b\) are upper bounds under the divisibility relation.
- The least common multiple under the divisibility relation is the least common multiple in the numerical sense, i.e., LCM.
- Common divisors of \(a,b\) are lower bounds.
- The greatest common divisor under the divisibility relation is the GCD.

For example, with \(a=12\) and \(b=18\):

\[
12\vee_d18=\operatorname{lcm}(12,18)=36
\]

\[
12\wedge_d18=\gcd(12,18)=6
\]

Since every pair of positive integers has a GCD and an LCM, the set of positive integers under divisibility is a lattice.

Note: the order here is not the usual numerical order. For instance, \(12\le_d36\) because 12 divides 36, while \(12\le_d18\) is false even though \(12<18\) numerically.

## 8. Lattice on a total order

If \((L,\le)\) is a totally ordered set, every pair \(x,y\) is comparable. Then:

\[
x\vee y=\max(x,y)
\]

\[
x\wedge y=\min(x,y)
\]

For example, on \(\mathbb{R}\) with the usual order:

\[
3\vee5=5,\qquad 3\wedge5=3
\]

On the interval \([0,1]\), the join is the larger value and the meet is the smaller value. Since every pair of real numbers has a min and a max, sets of real numbers with the usual order are lattices.

A total order always forms a lattice because min and max exist for every pair. The converse is false: a lattice can contain incomparable elements, like the pair \(a,b\) in the diamond diagram.

## 9. Algebraic laws of join and meet

In every lattice, join and meet satisfy fundamental identities. These laws can be used to transform expressions without going back to find bounds for each pair.

### 9.1. Commutativity

\[
x\vee y=y\vee x
\]

\[
x\wedge y=y\wedge x
\]

The order of the two input elements does not change the join or meet.

### 9.2. Associativity

\[
(x\vee y)\vee z=x\vee(y\vee z)
\]

\[
(x\wedge y)\wedge z=x\wedge(y\wedge z)
\]

Thanks to associativity, we can write \(x\vee y\vee z\) or \(x\wedge y\wedge z\) without needing parentheses for each pair.

### 9.3. Idempotence

\[
x\vee x=x
\]

\[
x\wedge x=x
\]

Combining an element with itself does not create a new element.

### 9.4. Absorption

\[
x\vee(x\wedge y)=x
\]

\[
x\wedge(x\vee y)=x
\]

Since \(x\wedge y\le x\), the join of \(x\) with an element lying below \(x\) is still \(x\). Similarly, \(x\vee y\ge x\), so the meet of \(x\) with an element lying above \(x\) is still \(x\).

### 9.5. Consistency with the order

The order relation can be recovered from join or meet:

\[
x\le y\iff x\vee y=y
\]

\[
x\le y\iff x\wedge y=x
\]

This shows that the two operations are not arbitrarily added operations; they encode the order structure of the lattice itself.

### 9.6. Monotonicity

If \(x\le y\), then for all \(z\):

\[
x\vee z\le y\vee z
\]

\[
x\wedge z\le y\wedge z
\]

Join and meet preserve the order in each argument. This property is useful when transforming bounds, states, or permission sets.

## 10. Duality principle in lattices

The laws of a lattice exhibit duality. If an identity using only \(\vee,\wedge\) and variables holds in every lattice, then the identity obtained by swapping:

\[
\vee\longleftrightarrow\wedge
\]

also holds in every lattice.

For example, the absorption law:

\[
x\vee(x\wedge y)=x
\]

has the dual law:

\[
x\wedge(x\vee y)=x
\]

This property is analogous to the duality principle of set algebra, in which union and intersection trade places.

Duality helps verify and remember laws in pairs. However, the operations must be swapped uniformly throughout the entire expression; do not replace just an individual symbol.

## 11. Bounded lattices

A lattice \(L\) is called a **bounded lattice** if it has:

- A least element \(0_L\), satisfying \(0_L\le x\) for all \(x\in L\).
- A greatest element \(1_L\), satisfying \(x\le1_L\) for all \(x\in L\).

Then:

\[
x\vee0_L=x,\qquad x\wedge1_L=x
\]

\[
x\vee1_L=1_L,\qquad x\wedge0_L=0_L
\]

The symbols \(0_L,1_L\) are abstract names for the least and greatest elements, not necessarily the numbers 0 and 1 under ordinary addition and multiplication.

For example, the power set lattice \((\mathcal{P}(U),\subseteq)\) is a bounded lattice with:

\[
0_L=\varnothing,\qquad 1_L=U
\]

The diamond lattice is also a bounded lattice with least element \(0\) and greatest element \(1\).

Not every lattice is bounded. For instance, \((\mathbb{Z},\le)\) is a lattice because min and max exist for every pair of integers, yet it has neither a least element nor a greatest element.

## 12. Distributive lattices

A lattice \(L\) is a **distributive lattice** if both distributive laws hold:

\[
x\wedge(y\vee z)
=(x\wedge y)\vee(x\wedge z)
\]

and:

\[
x\vee(y\wedge z)
=(x\vee y)\wedge(x\vee z)
\]

The power set lattice with join as union and meet as intersection is a distributive lattice, because set union and intersection satisfy both distributive laws.

Not every lattice is distributive. For example, the diamond lattice \(M_3\) with three elements \(a,b,c\) lying between \(0\) and \(1\), where every pair of distinct middle elements has meet equal to \(0\) and join equal to \(1\), is not distributive. For three distinct middle elements \(a,b,c\):

\[
a\wedge(b\vee c)=a\wedge1=a
\]

but:

\[
(a\wedge b)\vee(a\wedge c)=0\vee0=0
\]

Since \(a\ne0\), the two sides differ.

Therefore, when a problem requires using a distributive law, one must confirm that the lattice under consideration is distributive; this property cannot be inferred from the definition of a lattice alone.

## 13. Complete lattices

A lattice \(L\) is called a **complete lattice** if every subset \(S\subseteq L\), including the empty set, has:

- The join of all of \(S\), i.e., the least upper bound.
- The meet of all of \(S\), i.e., the greatest lower bound.

A complete lattice is stronger than an ordinary lattice. An ordinary lattice only requires join and meet for every pair of elements; a complete lattice requires them to exist for every subset.

For example, the power set \(\mathcal{P}(U)\) with the inclusion relation is a complete lattice:

\[
\bigvee_{A\in\mathcal{S}}A
=\bigcup_{A\in\mathcal{S}}A
\]

\[
\bigwedge_{A\in\mathcal{S}}A
=\bigcap_{A\in\mathcal{S}}A
\]

For the empty index set, the union of an empty family is \(\varnothing\), while the intersection of an empty family is by convention the base set \(U\). They are the least and greatest elements of the lattice, respectively.

Another example is the set \([0,1]\) with the usual order. Every subset of \([0,1]\) has a supremum and an infimum in \([0,1]\). For the empty set, the join and meet are the least element 0 and the greatest element 1, respectively. Thus this is a complete lattice.

## 14. Applications of lattices in computer science

### 14.1. Merging permission sets

Suppose access permissions are represented by subsets of a base permission set \(U\). The inclusion order describes the relation “has no more permissions than”:

\[
A\le B\iff A\subseteq B
\]

Join is union:

\[
A\vee B=A\cup B
\]

It represents the combined permission set when merging two roles. Meet is intersection:

\[
A\wedge B=A\cap B
\]

It represents the common permissions between two roles. This modeling approach helps analyze inherited permissions, shared permissions, and the principle of least privilege.

For example, the editor role has permissions \(\{read,write\}\), and the reviewer role has permissions \(\{read,approve\}\). When combining permissions via join, the permission set is:

\[
\{read,write,approve\}
\]

The common permissions via meet are:

\[
\{read\}
\]

### 14.2. State and dataflow analysis

In static analysis, a program can be modeled by abstract information states. A state represents the set of known properties, the domain of possible values, or information about variables.

The order relation indicates whether one state contains less or more information than another state. Join can merge information coming from two control branches; meet can represent the common portion of information under the chosen ordering.

For example, when two program branches arrive at a merge point, the analyzer needs to combine the results of the two branches to continue analysis. If the abstract domain is organized as a lattice, join provides a meaningful and uniquely determined merge operation.

### 14.3. Type hierarchies and privileges

In type systems or role models, the order can describe the inclusion relation between value sets or privileges. Join finds the smallest general type capable of containing two types; meet finds the largest specific type lying within both, if those results exist in the type domain under consideration.

This viewpoint helps explain certain operations in type systems, type merging at conditional branches, and combining role-based permissions. One must clearly define the order relation of the specific model before assigning meaning to join and meet.

## 15. Procedure to find join and meet of two elements

When working with a finite poset, join and meet can be found as follows:

1. **Identify the order relation:** state explicitly what \(x\le y\) means.
2. **List common upper bounds:** find \(u\) such that \(x\le u\) and \(y\le u\).
3. **Select the least upper bound:** find the element lying below all common upper bounds. If no such element exists, the join does not exist.
4. **List common lower bounds:** find \(l\) such that \(l\le x\) and \(l\le y\).
5. **Select the greatest lower bound:** find the element lying above all common lower bounds. If no such element exists, the meet does not exist.
6. **Verify uniqueness:** if the result exists in the poset, it is unique by antisymmetry.
7. **Check every pair:** only when every pair has both a join and a meet is the poset a lattice.

A short checklist:

| Question | Join | Meet |
|---|---|---|
| First condition | \(x\le j,\ y\le j\) | \(m\le x,\ m\le y\) |
| Extremum condition | \(j\le u\) for all upper bounds \(u\) | \(l\le m\) for all lower bounds \(l\) |
| Meaning | Least upper bound | Greatest lower bound |
| Notation | \(x\vee y\) | \(x\wedge y\) |

## 16. Common mistakes

1. **Confusing an upper bound with join:** an arbitrary upper bound is not necessarily the least upper bound.
2. **Confusing a lower bound with meet:** an arbitrary lower bound is not necessarily the greatest lower bound.
3. **Using numerical order instead of the order under consideration:** in the divisibility relation, \(a\le_d b\) means \(a\mid b\), not \(a\le b\) numerically.
4. **Assuming every poset is a lattice:** there may be pairs with no common upper bound or no common lower bound.
5. **Assuming every lattice is a total order:** a lattice can have incomparable elements.
6. **Confusing join/meet with ordinary union/intersection:** they coincide in the lattice of subsets under inclusion, but in a general lattice they must be determined from the order relation.
7. **Confusing a lattice with a distributive lattice:** distributivity is an additional condition, not included in the definition of a lattice.
8. **Confusing a bounded lattice with a complete lattice:** having a least and greatest element does not guarantee that every subset has a join and meet.
9. **Ignoring the empty set when discussing complete lattices:** one must use the convention that the empty join is the least element and the empty meet is the greatest element.

## Conclusion

In a poset, the join of two elements is the least upper bound and the meet is the greatest lower bound. A poset is a lattice when every pair of elements has both of these results. The join and meet operations are unique, commutative, associative, idempotent, and satisfy the two absorption laws.

With the inclusion order on a power set, join is union and meet is intersection. With the divisibility order on positive integers, join is LCM and meet is GCD; with a total order, they are max and min, respectively. The concepts of bounded lattice, distributive lattice, and complete lattice add stronger conditions, providing a foundation for modeling permission sets, type hierarchies, and state merging in computer science.

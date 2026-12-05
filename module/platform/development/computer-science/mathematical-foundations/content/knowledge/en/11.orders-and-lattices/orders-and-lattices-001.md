# Partial orders and total orders

In many problems, we need to compare objects to know which object comes first, is smaller, contains another object, or must be processed first. Not every pair of objects is always comparable. For example, two sets may not contain each other, two tasks may be independent, and two versions of data may have no before-after relationship.

A **partial order** describes an arrangement in which some pairs of elements may be incomparable. A **total order** adds the requirement that every pair of elements is comparable. These two concepts form the foundation for modeling dependencies, sorting, hierarchical structures, and multi-criteria systems.

## 1. Order relations on a set

Given a set \(A\). A binary relation \(\preceq\) on \(A\) is called a **partial order** if it satisfies three properties:

1. **Reflexivity:** every element is related to itself.

   \[
   \forall a\in A,\quad a\preceq a
   \]

2. **Antisymmetry:** if two elements are related in both directions, then they must be equal.

   \[
   \forall a,b\in A,\quad
   (a\preceq b\land b\preceq a)\Rightarrow a=b
   \]

3. **Transitivity:** if \(a\) precedes \(b\), and \(b\) precedes \(c\), then \(a\) precedes \(c\).

   \[
   \forall a,b,c\in A,\quad
   (a\preceq b\land b\preceq c)\Rightarrow a\preceq c
   \]

A set together with a partial order relation is called a **partially ordered set**, abbreviated as **poset**.

The notation \(\preceq\) is often read as “less than or equal to” or “precedes”, but its specific meaning depends on the problem. An order relation is not necessarily a numerical comparison relation.

## 2. Total orders

A partial order \(\preceq\) on \(A\) is called a **total order** (or linear order) if every pair of elements is comparable:

\[
\forall a,b\in A,\quad a\preceq b\lor b\preceq a
\]

Thus, every total order is a partial order, but a partial order is not necessarily a total order.

Examples:

- The relation \(\le\) on \(\mathbb{Z}\) is a total order. For any two integers \(a,b\), we always have \(a\le b\) or \(b\le a\).
- The inclusion relation \(\subseteq\) on the power set \(\mathcal{P}(A)\) is a partial order. Two subsets may not contain each other, so not every pair is comparable.

### Distinguishing the two types of orders

| Feature | Partial order | Total order |
|---|---|---|
| Reflexive | Yes | Yes |
| Antisymmetric | Yes | Yes |
| Transitive | Yes | Yes |
| Every pair comparable | Not required | Required |
| Examples | Set inclusion, divisibility | \(\le\) on integers |

The only difference in the definition is the condition that every pair is comparable. If one can find an incomparable pair, that relation is not a total order.

## 3. Examples of partial orders

### Set inclusion relation

Given the set \(U=\{a,b\}\), consider the power set:

\[
\mathcal{P}(U)=
\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

On this set, the relation \(\subseteq\) is a partial order:

- Reflexive: \(X\subseteq X\).
- Antisymmetric: if \(X\subseteq Y\) and \(Y\subseteq X\), then \(X=Y\).
- Transitive: if \(X\subseteq Y\) and \(Y\subseteq Z\), then \(X\subseteq Z\).

However, \(\{a\}\) and \(\{b\}\) are incomparable:

\[
\{a\}\nsubseteq\{b\},\qquad
\{b\}\nsubseteq\{a\}
\]

Because an incomparable pair exists, \(\subseteq\) is not a total order on \(\mathcal{P}(U)\).

### Divisibility relation

Consider the set of positive integers \(\mathbb{Z}_{>0}\). Define:

\[
a\preceq b\quad\Longleftrightarrow\quad a\mid b
\]

The notation \(a\mid b\) means there exists a positive integer \(k\) such that \(b=ak\).

The divisibility relation is a partial order on positive integers:

- Reflexive: \(a=a\cdot1\), so \(a\mid a\).
- Antisymmetric: if \(a\mid b\) and \(b\mid a\), then \(b=ak\), \(a=b\ell\) with positive integers \(k,\ell\). It follows that \(a=a k\ell\), so \(k\ell=1\), hence \(k=\ell=1\) and \(a=b\).
- Transitive: if \(a\mid b\) and \(b\mid c\), write \(b=ak\), \(c=b\ell\). Then \(c=a(k\ell)\), so \(a\mid c\).

However, 2 and 3 are incomparable because \(2\nmid3\) and \(3\nmid2\). Therefore, the divisibility relation is not a total order.

**Note on the domain:** the antisymmetry above uses positive integers. If considered on all integers with the divisibility relation, we have \(1\mid -1\) and \(-1\mid1\) but \(1\ne-1\), so that relation is not antisymmetric.

## 4. Examples of total orders

The relation \(\le\) on real numbers is a total order:

- \(a\le a\), so it is reflexive.
- If \(a\le b\) and \(b\le a\), then \(a=b\), so it is antisymmetric.
- If \(a\le b\) and \(b\le c\), then \(a\le c\), so it is transitive.
- For all \(a,b\in\mathbb{R}\), we always have \(a\le b\) or \(b\le a\), so every pair is comparable.

Another example is lexicographic order on character strings, once the alphabet has been ordered. We compare the first differing character; the string with the smaller character at that position comes first. If one string is a prefix of the other, the shorter string comes first by standard convention.

Lexicographic order can also be applied to tuples:

\[
(a_1,a_2)<_{\mathrm{lex}}(b_1,b_2)
\]

if \(a_1<b_1\), or \(a_1=b_1\) and \(a_2<b_2\). If the components are taken from a totally ordered set, the lexicographic order on fixed-length tuples is also a total order.

## 5. Comparable and incomparable elements

In a poset \((A,\preceq)\), two elements \(a,b\) are called **comparable** if:

\[
a\preceq b\quad\text{or}\quad b\preceq a
\]

If both conditions are false, they are **incomparable**.

Being incomparable does not mean that two elements are equal or unrelated in every aspect. It only means the order relation under consideration does not determine which element precedes the other.

For example, with the inclusion relation:

- \(\{a\}\) and \(\{a,b\}\) are comparable because \(\{a\}\subseteq\{a,b\}\).
- \(\{a\}\) and \(\{b\}\) are incomparable.

In a task management system, two independent tasks may have no before-after dependency relation. Forcing them into a total order can create an arbitrary order that the business logic does not require.

## 6. Strict orders

From a partial order \(\preceq\), we can define a strict order:

\[
a\prec b\quad\Longleftrightarrow\quad
a\preceq b\land a\ne b
\]

The relation \(\prec\) has the properties:

- **Irreflexive:** there is no \(a\prec a\).
- **Transitive:** if \(a\prec b\) and \(b\prec c\), then \(a\prec c\).
- **Asymmetric:** if \(a\prec b\), then \(b\prec a\) cannot hold.

For a total order, any two distinct elements are comparable in exactly one direction:

\[
a\ne b\Rightarrow(a\prec b\lor b\prec a)
\]

For example, from \(\le\) on integers, we obtain \(<\). From \(\subseteq\) on sets, we obtain the proper inclusion relation \(\subsetneq\).

When reading materials, pay attention to notation: \(\preceq\) usually includes the equality case, whereas \(\prec\) excludes the equality case.

## 7. Hasse diagrams

For a finite poset, a **Hasse diagram** is a visual way to represent the order relation without drawing every reflexive pair and every relation inferred from transitivity.

Reading rules:

- Each element is represented by a node.
- If \(a\prec b\) and there is no element \(c\) lying between \(a\) and \(b\), we connect \(a\) to \(b\).
- Smaller elements are placed lower than larger elements.
- Do not draw reflexive loops and do not draw transitive edges already inferred from paths.

For example, the poset \((\mathcal{P}(\{a,b\}),\subseteq)\) has the diagram:

~~~text
          {a,b}
          /   \
        {a}   {b}
          \   /
            {}
~~~

From the diagram, we can read:

- \(\varnothing\subseteq\{a\}\), \(\varnothing\subseteq\{b\}\).
- \(\{a\}\subseteq\{a,b\}\), \(\{b\}\subseteq\{a,b\}\).
- By transitivity, \(\varnothing\subseteq\{a,b\}\), even though no direct edge is drawn between these two nodes.
- \(\{a\}\) and \(\{b\}\) lie on the same level and have no upward/downward path connecting them, so they are incomparable.

A Hasse diagram helps quickly visualize the hierarchical structure, minimal/maximal elements, and incomparable pairs.

## 8. Least, greatest, minimal, and maximal elements

In a poset, four concepts must be distinguished:

- **Least element:** an element \(m\) satisfying \(m\preceq x\) for all \(x\in A\).
- **Greatest element:** an element \(M\) satisfying \(x\preceq M\) for all \(x\in A\).
- **Minimal element:** there is no other element smaller than it in the poset.
- **Maximal element:** there is no other element larger than it in the poset.

If a least element exists, it is unique. Similarly, if a greatest element exists, it is also unique. However, there can be multiple minimal elements or multiple maximal elements.

For example, consider the set \(A=\{2,3,6\}\) with the divisibility relation:

- 2 and 3 are minimal elements.
- 6 is a maximal element and is also the greatest element because \(2\mid6\), \(3\mid6\), \(6\mid6\).
- There is no least element: 2 does not divide 3 and 3 does not divide 2.

Therefore, “minimal” is not synonymous with “least”. A least element must be comparable to and precede every other element; a minimal element merely has no element lying below it.

## 9. Product order and lexicographic order

When each object has multiple components, an order on tuples can be defined in several ways.

### Product order (componentwise order)

If \(A\) and \(B\) have orders \(\preceq_A\), \(\preceq_B\), define on the product:

\[
(a_1,b_1)\preceq(a_2,b_2)
\]

if and only if:

\[
a_1\preceq_A a_2\land b_1\preceq_B b_2
\]

Example on \(\mathbb{N}_0^2\):

\[
(1,2)\preceq(3,4)
\]

because \(1\le3\) and \(2\le4\). However, \((1,3)\) and \((2,2)\) are incomparable: the first component increases from 1 to 2, while the second component decreases from 3 to 2.

Even when each axis has a total order, the product order is usually only a partial order.

### Lexicographic order

For tuples with the same number of components, the lexicographic order compares the first differing component. On \(\mathbb{N}_0^2\):

\[
(1,3)<_{\mathrm{lex}}(2,2)
\]

because the first component is \(1<2\), with no need to examine the second component.

If the components are taken from totally ordered sets, the lexicographic order is also a total order. Thus, the product order and the lexicographic order can produce different results on the same set of tuples.

## 10. Applications in computer science

### Task dependencies and topological sorting

Suppose \(a\preceq b\) means task \(a\) must finish before or at the same time as task \(b\). If the dependency relation has no cycles and is modeled by a partial order, there may exist multiple independent incomparable tasks.

A **topological order** is a listing of the vertices of a directed acyclic graph such that every edge \(u\to v\) places \(u\) before \(v\). It produces a total order consistent with the original partial constraints.

For example, if:

- Task A must finish before C.
- Task B must finish before C.
- A and B are independent.

We can process A before B or B before A, as long as both are before C. The chosen total order is an extension of the partial order.

If the dependency graph has a cycle, no topological order exists that satisfies all edges. A cycle represents a contradiction of the form “A before B, B before C, C before A”.

### Sorting and prioritization

A sorted list typically relies on a total order so that which element comes before or after can be determined for every pair. However, in systems with multiple independent criteria, a partial order better reflects the structure of the requirements.

For example, two requests may be respectively more important by urgency and by impact. If one request is more urgent but has lower impact, while the other is less urgent but has higher impact, neither request may dominate the other under the product order.

### Permissions and inheritance

The relation “role \(r_1\) has no more permissions than role \(r_2\)” can be modeled by the inclusion relation between permission sets:

\[
r_1\preceq r_2\quad\Longleftrightarrow\quad
Permissions(r_1)\subseteq Permissions(r_2)
\]

Two roles can have different permissions and not contain each other. In that case they are incomparable under this relation. Forcing all roles into a linear order can obscure differences in permissions.

### Versions and states

Configuration states can be ordered by the relation “contains no less information than” or “includes existing changes”. One state may add one group of information, and another state may add another group; two states do not necessarily have a before-after order.

Partial orders help model the evolution of states without imposing an artificial linear sequence.

## 11. Procedure to check whether a relation is an order

Given a relation \(R\) on a set \(A\), check in sequence:

1. **Identify the exact domain:** is the relation being considered on integers, positive integers, subsets, or other objects?
2. **Check reflexivity:** for all \(a\in A\), does \(aRa\) hold?
3. **Check antisymmetry:** if \(aRb\) and \(bRa\), must \(a=b\)?
4. **Check transitivity:** from \(aRb\) and \(bRc\), does \(aRc\) follow?
5. **Conclude partial order:** only when all three conditions above hold.
6. **Check comparability:** for all \(a,b\in A\), does at least one of \(aRb\) or \(bRa\) hold?
7. **Conclude total order:** only when the relation is already a partial order and every pair is comparable.

If a property fails, provide a specific pair or triple as a counterexample. One counterexample suffices to refute the corresponding property.

## 12. Common mistakes

- **Confusing antisymmetry with symmetry:** antisymmetry does not require \(aRb\) to imply \(bRa\); it only states that if both directions hold then \(a=b\).
- **Forgetting to check the domain:** a relation can be an order on positive integers but not an order on all integers.
- **Assuming every poset has every pair comparable:** this is the additional condition of a total order.
- **Confusing a partial order with a strict order:** a partial order \(\preceq\) is reflexive; a strict order \(\prec\) is irreflexive.
- **Confusing minimal with least:** there can be multiple minimal elements, but at most one least element.
- **Confusing product order with lexicographic order:** the product order compares every component; the lexicographic order stops at the first differing component.
- **Arbitrarily creating an order between independent elements:** two incomparable elements do not necessarily need to be forced into before or after in the original model.
- **Not checking for cycles in dependencies:** a dependency relation with a cycle cannot be topologically sorted.

## 13. Self-check

**Exercise 1.** Is the relation \(\le\) on \(\mathbb{Z}\) a partial order or a total order?

It is a total order: it is reflexive, antisymmetric, transitive, and every pair of integers is comparable.

**Exercise 2.** Is the relation \(\subseteq\) on \(\mathcal{P}(\{a,b\})\) a total order?

No. The two sets \(\{a\}\) and \(\{b\}\) do not contain each other, so they are incomparable. The relation is still a partial order.

**Exercise 3.** Is the divisibility relation on positive integers a partial order?

Yes. This relation is reflexive, antisymmetric, and transitive. It is not a total order because 2 and 3 do not divide each other.

**Exercise 4.** In the poset \(\{2,3,6\}\) with the divisibility relation, which elements are minimal and which element is least?

2 and 3 are the minimal elements. There is no least element because no element in the set divides both 2 and 3.

**Exercise 5.** Does the product order on \(\mathbb{N}_0^2\) compare the two tuples \((1,3)\) and \((2,2)\)?

No. \(1\le2\) is true but \(3\le2\) is false; the reverse direction is also false because \(2\le1\) does not hold. The two tuples are incomparable under the product order.

**Exercise 6.** Why can there be multiple topological orders for the same dependency graph?

Because independent tasks have no before-after constraints. Their positions can be swapped while still keeping every prerequisite task before its dependent tasks.

A partial order describes the actual comparison constraints between objects; a total order adds comparability for every pair. Distinguishing the two types of orders helps properly model dependency and hierarchical relations, while supporting sorting, graph analysis, and designing multi-criteria systems.

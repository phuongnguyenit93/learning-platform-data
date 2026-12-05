# Cartesian products and ordered tuples

When modeling data, we often need to pair an element from one set with an element from another set. For instance, a point on a plane is determined by a horizontal coordinate and a vertical coordinate; a record may consist of a user ID and a role ID; a directed edge is determined by a starting vertex and an ending vertex. These structures can all be described using **Cartesian products** and **ordered tuples**.

The Cartesian product gives all ways of choosing one element from each set in the exact order. An ordered tuple preserves the position of each component, so swapping two components generally produces a different object. This is the foundation for defining relations, multi-argument functions, coordinates, data tables, and many discrete structures in computer science.

## 1. Ordered pairs

An **ordered pair** is a structure consisting of two components placed in two specific positions, usually written \((a,b)\). The first component is \(a\), and the second component is \(b\).

Two ordered pairs are equal if and only if their corresponding components are equal:

\[
(a,b)=(c,d)\iff (a=c)\land(b=d).
\]

Component order matters. In general:

\[
(a,b)\ne(b,a)\quad\text{when }a\ne b.
\]

For example, the coordinates \((2,5)\) represent the point with x-coordinate 2 and y-coordinate 5. The pair \((5,2)\) represents a different point. Similarly, the pair (sender, recipient) in a message cannot be swapped arbitrarily because the roles of the two positions are different.

An ordered pair allows the two components to be identical. For example, \((3,3)\) is a valid pair; there is no requirement that the two components must be distinct.

## 2. Definition of Cartesian product

Given two sets \(A\) and \(B\). The **Cartesian product** of \(A\) and \(B\), denoted \(A\times B\), is the set of all ordered pairs whose first component belongs to \(A\) and whose second component belongs to \(B\):

\[
A\times B=\{(a,b)\mid a\in A\land b\in B\}.
\]

In other words, to form an element of \(A\times B\):

1. Choose an element \(a\) from \(A\).
2. Choose an element \(b\) from \(B\).
3. Combine them in order into the pair \((a,b)\).

**Example.** Given:

\[
A=\{1,2\},\qquad B=\{x,y,z\}.
\]

Then:

\[
A\times B=
\{(1,x),(1,y),(1,z),(2,x),(2,y),(2,z)\}.
\]

There are 2 ways to choose the first component and 3 ways to choose the second component, so there are 6 pairs.

We can represent the pairing process using a table:

| \(A\backslash B\) | \(x\) | \(y\) | \(z\) |
|---|---|---|---|
| \(1\) | \((1,x)\) | \((1,y)\) | \((1,z)\) |
| \(2\) | \((2,x)\) | \((2,y)\) | \((2,z)\) |

Each cell in the table corresponds to exactly one ordered pair. The Cartesian product is the set of cells formed, not numerical multiplication of values in the two sets.

## 3. Why does the order of the two sets matter?

Swapping the order of the two sets swaps the positions of the components:

\[
A\times B=\{(a,b)\mid a\in A,b\in B\},
\]

\[
B\times A=\{(b,a)\mid b\in B,a\in A\}.
\]

With \(A=\{1,2\}\) and \(B=\{x,y\}\):

\[
A\times B=\{(1,x),(1,y),(2,x),(2,y)\},
\]

\[
B\times A=\{(x,1),(x,2),(y,1),(y,2)\}.
\]

These two sets are generally not equal because the ordered pairs differ. However, there is a natural one-to-one correspondence between them:

\[
f:A\times B\rightarrow B\times A,\qquad f(a,b)=(b,a).
\]

This swapping mapping is a bijection, so the two products have the same number of elements when \(A,B\) are finite, even though the elements of the two sets are not necessarily the same.

As a special case, if \(A=B\), we have \(A\times A\). Then:

\[
A\times A=\{(a,b)\mid a,b\in A\}.
\]

Even when the two component sets are the same, the pair \((a,b)\) is still ordered. If \(a\ne b\), the pairs \((a,b)\) and \((b,a)\) are two different elements of \(A\times A\).

## 4. Basic properties of Cartesian products

### 4.1. Product with the empty set

If one of the two sets is empty, it is impossible to choose both components to form a pair:

\[
A\times\varnothing=\varnothing,\qquad
\varnothing\times A=\varnothing.
\]

This holds even when the other set is non-empty.

### 4.2. Distributive properties over union and intersection

For sets \(A,B,C\):

\[
(A\cup B)\times C
=(A\times C)\cup(B\times C),
\]

\[
(A\cap B)\times C
=(A\times C)\cap(B\times C).
\]

Similarly, the identities can be applied in the second component:

\[
A\times(B\cup C)
=(A\times B)\cup(A\times C).
\]

For example, if a user can belong to the employee group \(E\) or the manager group \(M\), then the (user, permission) pairs formed from \(E\cup M\) are precisely the union of the pairs formed from each group.

### 4.3. Non-commutativity of the product

Union and intersection are commutative, but the Cartesian product is not in general:

\[
A\times B\ne B\times A.
\]

Do not confuse two sets having the same cardinality with them being equal. For two finite sets, \(|A\times B|=|B\times A|\), but that only says the number of elements is equal.

### 4.4. Product of three sets

For three sets \(A,B,C\), we can combine them sequentially to form triples:

\[
A\times B\times C
=\{(a,b,c)\mid a\in A,b\in B,c\in C\}.
\]

In common notation, \((a,b,c)\) is an ordered triple. If the binary product is defined via nested pairs, \((A\times B)\times C\) contains elements of the form \(((a,b),c)\), while \(A\times(B\times C)\) contains elements of the form \((a,(b,c))\). These two ways of grouping have a natural bijection, though they are not necessarily the exact same set depending on the chosen encoding of ordered pairs.

## 5. Multi-component ordered tuples

An **ordered \(n\)-tuple** is a finite sequence:

\[
(a_1,a_2,\ldots,a_n),
\]

in which each component has a specific position. Two \(n\)-tuples are equal when all corresponding components are equal:

\[
(a_1,\ldots,a_n)=(b_1,\ldots,b_n)
\iff
\forall i\in\{1,\ldots,n\},\ a_i=b_i.
\]

For example, the tuple \((2026,\text{vi},\text{active})\) can represent three fields (year, language, status) of a configuration. Changing it to \((\text{vi},2026,\text{active})\) alters the meaning of the positions.

If the components belong respectively to \(A_1,A_2,\ldots,A_n\), the general Cartesian product is:

\[
A_1\times A_2\times\cdots\times A_n
=\{(a_1,\ldots,a_n)\mid a_i\in A_i\text{ for all }i\}.
\]

Each tuple has exactly \(n\) positions. The component sets are not required to be distinct; a set can appear in multiple positions.

## 6. Cartesian powers

When all components are drawn from the same set \(A\), we use the **Cartesian power**:

\[
A^n=\underbrace{A\times A\times\cdots\times A}_{n\text{ times}}
=\{(a_1,\ldots,a_n)\mid a_i\in A\}.
\]

For example, if \(A=\{0,1\}\), then:

\[
A^2=\{(0,0),(0,1),(1,0),(1,1)\}.
\]

These 2-tuples can also be viewed as binary strings of length 2. Similarly, \(A^3\) contains triples, and if \(A=\{0,1\}\), there are 8 binary strings of length 3.

By common convention, \(A^0\) is the set containing only the empty tuple:

\[
A^0=\{()\}.
\]

This convention keeps counting formulas and recursive definitions consistent. If \(A=\varnothing\) and \(n>0\), then \(A^n=\varnothing\); whereas \(A^0\) still contains the empty tuple.

## 7. Cardinality of Cartesian products

For two finite sets \(A,B\), the number of elements in the Cartesian product equals the product of the numbers of elements in each set:

\[
|A\times B|=|A|\cdot|B|.
\]

Reason: for each element \(a\in A\), there are exactly \(|B|\) ways to choose the second component. There are \(|A|\) choices for the first component, so the total number of pairs is \(|A|\cdot|B|\).

For \(n\) finite sets:

\[
|A_1\times\cdots\times A_n|
=\prod_{i=1}^{n}|A_i|.
\]

If all components belong to \(A\), we have:

\[
|A^n|=|A|^n.
\]

**Example.** A code consists of 4 characters, each chosen from 10 digits, and positions are allowed to repeat. The number of possible codes is:

\[
10^4=10000.
\]

If repetition is not allowed, it is no longer all of \(A^4\); the number of choices depends on the positions having to receive distinct values. With 4 distinct positions drawn from 10 digits, the number of tuples is \(10\cdot9\cdot8\cdot7\).

## 8. Cartesian products and relations

A binary relation from set \(A\) to set \(B\) is a subset of the Cartesian product:

\[
R\subseteq A\times B.
\]

Each pair \((a,b)\in R\) indicates that object \(a\) is related by \(R\) to object \(b\).

**Example.** Given \(A=\{1,2,3\}\), \(B=\{a,b\}\), and:

\[
R=\{(1,a),(2,a),(2,b)\}.
\]

We have \(R\subseteq A\times B\). Not every pair in the product belongs to the relation; the Cartesian product provides all possible pairs, while the relation selects those pairs satisfying a condition.

If \(A=B\), a relation \(R\subseteq A\times A\) is called a relation on \(A\). Properties such as reflexivity, symmetry, antisymmetry, and transitivity are defined by examining pairs or tuples of elements in this product.

A function \(f:A\rightarrow B\) can also be represented as a set of pairs:

\[
\{(a,f(a))\mid a\in A\}\subseteq A\times B.
\]

Unlike an arbitrary relation, each element \(a\in A\) must appear with exactly one output value in \(B\). Thus, the Cartesian product is the space containing all possible input-output pairs; the function condition selects exactly one output for each input.

## 9. Applications in computer science

### 9.1. Coordinates and state spaces

The coordinate plane can be modeled by \(\mathbb R\times\mathbb R=\mathbb R^2\). Each point is a pair \((x,y)\) with two real coordinates. Three-dimensional space corresponds to \(\mathbb R^3\).

In a system, a state may consist of multiple components, for example:

\[
State=UserId\times SessionId\times Status.
\]

Each state is an ordered tuple; the first position is always the user ID, the second position is the session ID, and the third position is the status.

### 9.2. Data tables and composite keys

A data table can be viewed as a subset of the product of the value domains of each column:

\[
Rows\subseteq UserId\times ProductId\times Quantity.
\]

Each row is a triple (user, product, quantity). If the primary key is the pair (user, product), the uniqueness condition can express that two rows with the same two key components must be the same row.

### 9.3. Directed graphs

With a vertex set \(V\), the set of directed edges is a relation:

\[
E\subseteq V\times V.
\]

An edge \((u,v)\) represents an arc from \(u\) to \(v\). In general, \((u,v)\) and \((v,u)\) are two different arcs. An undirected graph can be modeled by a symmetric relation or by unordered edges depending on the representation.

### 9.4. Nested loops

When iterating over every pair of indices in two ranges, a program is iterating over a Cartesian product:

~~~text
for i in 0 .. m-1:
    for j in 0 .. n-1:
        process(i, j)
~~~

The pairs processed are precisely:

\[
\{(i,j)\mid 0\le i<m,\ 0\le j<n\}.
\]

If each processing step takes constant time, the number of calls to process is \(mn\), so this work has complexity \(\Theta(mn)\) when \(m,n\) grow together and both are positive.

If only pairs with \(i<j\) are processed, we do not iterate over the entire product \(A\times A\), but only a subset of it. With \(n\) indices, the number of such pairs is \(n(n-1)/2\).

## 10. Common mistakes

| Mistake | Why it is wrong | How to check |
|---|---|---|
| Assuming \(A\times B=B\times A\) | Pairs are ordered, so swapping component positions changes the object | Write out one pair from each product and compare |
| Confusing Cartesian product with numerical multiplication | Cartesian product produces a set of pairs or tuples | Use the definition \(\{(a,b)\mid a\in A,b\in B\}\) |
| Thinking components must be distinct | The pair \((a,a)\) is completely valid if \(a\) belongs to both sets | Check the definition; do not add an extra distinctness condition |
| Thinking every pair in the product is a relation | A relation is only a subset of the product | Check the condition for a pair to belong to the relation |
| Confusing the number of elements with the elements of the product | The cardinality formula only counts the number of pairs | List the pairs before calculating the count |
| Ignoring the empty set case | There is no way to choose all components | Use \(A\times\varnothing=\varnothing\) |
| Mechanically treating different triple groupings as the same set | Nested pairs have different structures | Write \(((a,b),c)\) and \((a,(b,c))\) explicitly |

## 11. Self-check exercises

**Question 1.** Given \(A=\{1,2\}\), \(B=\{a,b,c\}\). List \(A\times B\) and \(B\times A\). Are the two sets equal?

**Question 2.** If \(|A|=4\) and \(|B|=7\), how many elements are in \(A\times B\)?

**Question 3.** With \(A=\{0,1\}\), list \(A^3\) and state the number of elements.

**Question 4.** Given \(A=\{1,2,3\}\), \(B=\{x,y\}\), and \(R=\{(1,x),(3,y)\}\). Why is \(R\) a relation from \(A\) to \(B\)?

**Question 5.** A graph has 5 vertices. How many ordered pairs can exist in \(V\times V\), including pairs of the form \((v,v)\)?

**Question 6.** Distinguish \((A\times B)\times C\) from \(A\times(B\times C)\) and state the natural correspondence between them.

### Suggested answers

1. \(A\times B=\{(1,a),(1,b),(1,c),(2,a),(2,b),(2,c)\}\); \(B\times A=\{(a,1),(a,2),(b,1),(b,2),(c,1),(c,2)\}\). The two sets are not equal in general.
2. \(4\cdot7=28\).
3. \(A^3=\{(0,0,0),(0,0,1),(0,1,0),(0,1,1),(1,0,0),(1,0,1),(1,1,0),(1,1,1)\}\), having \(2^3=8\) elements.
4. Because every pair in \(R\) has its first component in \(A\) and its second component in \(B\), so \(R\subseteq A\times B\).
5. \(5^2=25\) pairs.
6. Elements of the first product have the form \(((a,b),c)\), while elements of the second product have the form \((a,(b,c))\). The natural bijection sends \(((a,b),c)\) to \((a,(b,c))\).

## Conclusion

The Cartesian product \(A\times B\) is the set of ordered pairs with the first component belonging to \(A\) and the second component belonging to \(B\). Ordered tuples generalize this idea to multiple components, while Cartesian powers describe tuples where every position is drawn from the same set. These structures help represent relations, functions, coordinates, records, graph edges, and state spaces. When using them, preserve component order, distinguish the product from a relation which is a subset of the product, and apply the cardinality formula according to the number of choices for each component.
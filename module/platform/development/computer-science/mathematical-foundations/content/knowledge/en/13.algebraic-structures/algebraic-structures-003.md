# Groups, inverses, and standard examples

In abstract algebra, an operation can be studied through the rules it satisfies, rather than only through specific numbers. A **group** is an algebraic structure consisting of a set together with a binary operation, in which the operation is associative, has an identity element, and every element has an inverse. These rules form a unified framework for studying addition, invertible multiplication, function composition, and symmetry transformations.

The concept of a group explains why many different operations exhibit the same algebraic behavior. For instance, the integers under addition, the nonzero real numbers under multiplication, and the rotations of a square under composition all form groups. Groups are also foundational to modular arithmetic, cryptography, coding theory, geometry, and algorithms on discrete structures.

This lesson belongs to the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, where learners build the ability to reason about mathematical structures and model operations. We will define groups, clarify identity and inverse elements, prove several basic properties, and then examine examples and counterexamples.

## 1. Binary operations and algebraic structures

Let \(S\) be a set. A **binary operation** on \(S\) is a rule that takes two elements of \(S\) and returns an element also belonging to \(S\). Written as:

\[
*:S\times S\to S
\]

For \(a,b\in S\), the result is denoted \(a*b\).

The condition that the output belongs to \(S\) is called **closure**:

\[
\forall a,b\in S,\quad a*b\in S
\]

For example, addition is a binary operation on \(\mathbb{Z}\), because the sum of two integers is always an integer. Division is not a binary operation on \(\mathbb{Z}\), because for example \(1/2\notin\mathbb{Z}\), and furthermore division by 0 is undefined.

An algebraic structure typically consists of:

- A set of elements.
- One or more operations defined on that set.
- Axioms describing the behavior of the operations.

A group is a structure with one binary operation satisfying four conditions: closure, associativity, existence of an identity, and existence of inverses.

## 2. Definition of a group

A **group** is a pair \((G,*)\), where \(G\) is a nonempty set and \(*\) is a binary operation on \(G\), satisfying the following axioms.

### 2.1. Closure

For all \(a,b\in G\):

\[
a*b\in G
\]

The result of the operation stays within the set under consideration. If closure fails, the operation does not form a group structure on that set.

### 2.2. Associativity

For all \(a,b,c\in G\):

\[
(a*b)*c=a*(b*c)
\]

Parentheses can be regrouped in an operation involving multiple elements without changing the result. Associativity does not mean that the order of elements may be changed.

For example, integer addition is associative:

\[
(2+3)+4=2+(3+4)
\]

But subtraction is not associative:

\[
(8-5)-2=1,\qquad 8-(5-2)=5
\]

### 2.3. Identity element

There exists an element \(e\in G\) such that for all \(a\in G\):

\[
e*a=a*e=a
\]

The element \(e\) is called the **identity element**.

The identity can differ depending on the operation:

- For addition, the identity is \(0\), because \(0+a=a+0=a\).
- For multiplication, the identity is \(1\), because \(1\cdot a=a\cdot1=a\).
- For function composition or transformations, the identity is the transformation that leaves the object unchanged.

### 2.4. Inverse element

For each \(a\in G\), there exists an element \(b\in G\) such that:

\[
a*b=b*a=e
\]

The element \(b\) is called the **inverse** of \(a\), denoted \(a^{-1}\). Thus:

\[
a*a^{-1}=a^{-1}*a=e
\]

In a group, every element must have an inverse belonging to the set \(G\) itself.

The notation \(a^{-1}\) is an abstract notation for the inverse under the operation under consideration. It does not always mean \(1/a\). For an additive group, the inverse of \(a\) is \(-a\); for a group of transformations, the inverse is the transformation that returns the object to its initial state.

### 2.5. Abelian group

A group is called an **Abelian group** (or commutative group) if the operation also satisfies:

\[
a*b=b*a,\qquad \forall a,b\in G
\]

Commutativity is an additional condition, not included in the definition of a general group. There exist groups in which the order of performing the operation changes the result.

## 3. Identity and inverses are unique

The group axioms guarantee that the identity element and inverses are unambiguous.

### 3.1. Uniqueness of the identity element

Suppose \(e\) and \(e'\) are both identity elements of \(G\). Because \(e\) is an identity:

\[
e*e'=e'
\]

Because \(e'\) is also an identity:

\[
e*e'=e
\]

Hence \(e=e'\). Thus the identity element of a group is unique.

### 3.2. Uniqueness of the inverse

Suppose \(b\) and \(c\) are both inverses of \(a\), that is:

\[
a*b=b*a=e,\qquad a*c=c*a=e
\]

Then:

\[
\begin{aligned}
b
&=b*e\\
&=b*(a*c)\\
&=(b*a)*c\\
&=e*c\\
&=c
\end{aligned}
\]

We used associativity and the definition of the inverse. Because \(b=c\), the inverse of each element is unique.

Therefore the notation \(a^{-1}\) unambiguously specifies a single element in the group.

## 4. Basic properties of inverses

From the group axioms, we deduce several important rules.

### 4.1. Inverse of the identity

\[
e^{-1}=e
\]

Because \(e*e=e\), \(e\) is its own inverse. The uniqueness of the inverse ensures no other element is the inverse of \(e\).

### 4.2. Inverse of an inverse

\[
(a^{-1})^{-1}=a
\]

Indeed, \(a^{-1}*a=a*a^{-1}=e\), so \(a\) is the inverse of \(a^{-1}\).

### 4.3. Inverse of a product

For all \(a,b\in G\):

\[
\boxed{(a*b)^{-1}=b^{-1}*a^{-1}}
\]

The order is reversed. We verify:

\[
\begin{aligned}
(a*b)*(b^{-1}*a^{-1})
&=a*(b*b^{-1})*a^{-1}\\
&=a*e*a^{-1}\\
&=e
\end{aligned}
\]

Similarly:

\[
(b^{-1}*a^{-1})*(a*b)=e
\]

Therefore \(b^{-1}*a^{-1}\) is the inverse of \(a*b\).

If the group is Abelian, the operation is commutative so it can be written equivalently as \(a^{-1}*b^{-1}\). In a non-commutative group, one must not arbitrarily change this order.

### 4.4. Equations can cancel the same element

If \(a*x=a*y\), we multiply both sides on the left by \(a^{-1}\):

\[
a^{-1}*(a*x)=a^{-1}*(a*y)
\]

Using associativity and \(a^{-1}*a=e\):

\[
e*x=e*y
\]

It follows that:

\[
x=y
\]

This is the **left cancellation law**. Similarly, if \(x*a=y*a\), we multiply on the right by \(a^{-1}\) and obtain \(x=y\), called the right cancellation law.

The cancellation law is a consequence of the existence of inverses. It helps solve equations in a group without needing to assume that the operation is commutative.

## 5. Example 1: integers with addition

Consider:

\[
(\mathbb{Z},+)
\]

We check the four axioms:

- **Closure:** if \(a,b\in\mathbb{Z}\), then \(a+b\in\mathbb{Z}\).
- **Associativity:** \((a+b)+c=a+(b+c)\).
- **Identity:** \(0\), because \(a+0=0+a=a\).
- **Inverse:** for each \(a\), the element \(-a\) belongs to \(\mathbb{Z}\) and \(a+(-a)=(-a)+a=0\).

Thus \((\mathbb{Z},+)\) is a group. Because integer addition is also commutative, this is an Abelian group.

Similarly:

\[
(\mathbb{Q},+),\qquad(\mathbb{R},+)
\]

are both Abelian groups.

The set of nonnegative natural numbers with addition is not a group, because positive numbers have no additive inverse in this set. For instance, there is no \(b\in\mathbb{N}_0\) such that \(3+b=0\).

## 6. Example 2: nonzero real numbers with multiplication

Consider the set:

\[
\mathbb{R}^{\times}=\mathbb{R}\setminus\{0\}
\]

with ordinary multiplication.

We check:

- **Closure:** the product of two nonzero real numbers remains nonzero.
- **Associativity:** \((ab)c=a(bc)\).
- **Identity:** \(1\), because \(1a=a1=a\).
- **Inverse:** for every \(a\ne0\), the number \(1/a\) is a nonzero real number and \(a(1/a)=1\).

Thus \((\mathbb{R}^{\times},\cdot)\) is an Abelian group.

If we replace the underlying set with all of \(\mathbb{R}\), including 0, the structure is no longer a group under multiplication: 0 has no multiplicative inverse because there exists no real number \(b\) such that \(0\cdot b=1\).

This example shows that choosing the set is an essential part of an algebraic structure. The same operation can form a group on one set but fail to form a group on a larger set.

## 7. Example 3: additive group modulo \(n\)

For a positive integer \(n\), the set of residue classes modulo \(n\) is denoted:

\[
\mathbb{Z}_n=\{[0],[1],\ldots,[n-1]\}
\]

Addition modulo \(n\) is defined as:

\[
[a]+[b]=[a+b]
\]

where the result is taken as a residue class modulo \(n\).

Example with \(n=5\):

\[
[3]+[4]=[7]=[2]
\]

because \(7\equiv2\pmod5\).

We have:

- **Closure:** the sum of two residue classes is still a residue class modulo \(n\).
- **Associativity:** inherited from the associativity of integer addition.
- **Identity:** \([0]\).
- **Inverse:** the additive inverse of \([a]\) is \([-a]\), equivalent to \([n-a]\) if \(a\ne0\).

Because modular addition is commutative, \((\mathbb{Z}_n,+)\) is a finite Abelian group.

### 7.1. Operation table in \(\mathbb{Z}_5\)

| \(+\) | [0] | [1] | [2] | [3] | [4] |
|---|---:|---:|---:|---:|---:|
| **[0]** | [0] | [1] | [2] | [3] | [4] |
| **[1]** | [1] | [2] | [3] | [4] | [0] |
| **[2]** | [2] | [3] | [4] | [0] | [1] |
| **[3]** | [3] | [4] | [0] | [1] | [2] |
| **[4]** | [4] | [0] | [1] | [2] | [3] |

From the table:

- The row and column of \([0]\) leave elements unchanged, so \([0]\) is the identity.
- \([1]\) and \([4]\) are an inverse pair because \([1]+[4]=[0]\).
- \([2]\) and \([3]\) are an inverse pair because \([2]+[3]=[0]\).
- \([0]\) is its own inverse.

Modular addition is useful when modeling wrap-around counters, cyclic indices, periodic time, and cyclic states.

## 8. Example 4: multiplicative group modulo \(n\) and invertibility condition

Not every residue class modulo \(n\) has a multiplicative inverse. We consider the set of residue classes coprime to \(n\):

\[
\mathbb{Z}_n^\times=
\{[a]\in\mathbb{Z}_n\mid\gcd(a,n)=1\}
\]

with multiplication modulo \(n\).

A residue class \([a]\) has a multiplicative inverse when there exists \([b]\) such that:

\[
[a][b]=[1]
\]

This is equivalent to:

\[
ab\equiv1\pmod n
\]

By Bézout's theorem, such an inverse exists if and only if \(\gcd(a,n)=1\).

Example with \(n=8\):

\[
\mathbb{Z}_8^\times=\{[1],[3],[5],[7]\}
\]

We have:

\[
[3]\cdot[3]=[9]=[1]
\]

so \([3]^{-1}=[3]\). Similarly:

\[
[5]\cdot[5]=[25]=[1],\qquad
[7]\cdot[7]=[49]=[1]
\]

The multiplicative group modulo 8 has identity \([1]\), and every element in the set above has an inverse. Modular multiplication is commutative, so this is an Abelian group.

If we take all of \(\mathbb{Z}_8\) with multiplication modulo 8, the structure is not a group because \([0]\), \([2]\), \([4]\), \([6]\) have no multiplicative inverse.

## 9. Example 5: permutation groups

A **permutation** of a finite set \(A\) is a bijection from \(A\) to itself. The set of all permutations of \(A\), with function composition, forms a group.

The permutation group of an \(n\)-element set is denoted \(S_n\), also called the symmetric group of degree \(n\).

We check:

- **Closure:** the composition of two bijections is still a bijection.
- **Associativity:** function composition is associative.
- **Identity:** the identity function \(id_A\), with \(id_A(x)=x\).
- **Inverse:** every bijection has an inverse function, which is also a bijection from \(A\) to \(A\).

Thus \(S_n\) is a group.

### 9.1. Example with a three-element set

Let \(A=\{1,2,3\}\). Consider the permutation:

\[
\sigma:
\begin{cases}
1\mapsto2\\
2\mapsto3\\
3\mapsto1
\end{cases}
\]

The inverse of \(\sigma\) returns each element to its original position:

\[
\sigma^{-1}:
\begin{cases}
1\mapsto3\\
2\mapsto1\\
3\mapsto2
\end{cases}
\]

We have:

\[
\sigma^{-1}\circ\sigma
=\sigma\circ\sigma^{-1}=id_A
\]

The group \(S_3\) has \(3!=6\) permutations. For \(n\ge3\), the group \(S_n\) is not commutative in general: composing two permutations can depend on the order of execution.

This provides an important example of a non-Abelian group.

## 10. Example 6: groups of invertible matrices

Given a number field \(F\), consider the set of \(n\times n\) square matrices with nonzero determinant:

\[
GL_n(F)=\{A\in F^{n\times n}\mid\det(A)\ne0\}
\]

with matrix multiplication.

The matrices in this set are all invertible:

- **Closure:** the product of two invertible matrices is still invertible because \((AB)^{-1}=B^{-1}A^{-1}\).
- **Associativity:** matrix multiplication is associative.
- **Identity:** the identity matrix \(I_n\).
- **Inverse:** by definition, each matrix with nonzero determinant has an inverse matrix of the same size.

Hence \(GL_n(F)\) is a group, called the general linear group.

For \(n\ge2\), this group is not commutative in general because matrix multiplication is not commutative. For instance, over the real numbers, set:

\[
A=\begin{bmatrix}1&1\\0&1\end{bmatrix},
\qquad
B=\begin{bmatrix}1&0\\1&1\end{bmatrix}
\]

We have:

\[
AB=\begin{bmatrix}2&1\\1&1\end{bmatrix},
\qquad
BA=\begin{bmatrix}1&1\\1&2\end{bmatrix}
\]

so \(AB\ne BA\). Both matrices have determinant equal to 1, so both belong to \(GL_2(\mathbb{R})\).

## 11. Examples of structures that are not groups

Examining counterexamples helps understand the individual role of each axiom.

### 11.1. Natural numbers with addition

\[
(\mathbb{N}_0,+)
\]

has closure, associativity, and identity 0. However, the number 2 has no additive inverse in \(\mathbb{N}_0\), because there is no nonnegative natural number \(b\) such that \(2+b=0\). Therefore this is not a group.

### 11.2. Integers with multiplication

\[
(\mathbb{Z},\cdot)
\]

has closure, associativity, and identity 1. However, the element 2 has no multiplicative inverse in \(\mathbb{Z}\), because \(1/2\notin\mathbb{Z}\). Therefore it is not a group.

### 11.3. Nonzero integers with multiplication

\[
(\mathbb{Z}\setminus\{0\},\cdot)
\]

is still not a group. For example, 2 has no multiplicative inverse that is an integer. Removing 0 is not enough; we must ensure that every element has an inverse belonging to the set under consideration.

### 11.4. Subtraction on integers

Subtraction has closure on \(\mathbb{Z}\), but is not associative:

\[
(8-5)-2=1\ne5=8-(5-2)
\]

Therefore \((\mathbb{Z},-)\) is not a group.

### 11.5. Singular matrices

The set of all square matrices with multiplication has closure, associativity, and an identity matrix. However, a singular matrix with determinant 0 has no inverse. Therefore the set of all square matrices is not a multiplicative group; only the set of invertible matrices forms a group.

## 12. Order of a group and order of an element

If a group \(G\) has finitely many elements, its number of elements is called the **order of the group**, denoted \(|G|\).

Examples:

\[
|\mathbb{Z}_5|=5,\qquad |S_3|=6
\]

If \(G\) has infinitely many elements, we call it an infinite group.

For an element \(a\in G\), the **order of the element** is the smallest positive integer \(k\) such that:

\[
a^k=e
\]

if such a \(k\) exists. Here powers are defined according to the group operation:

\[
a^2=a*a,\qquad a^3=a*a*a
\]

If no such positive integer \(k\) exists, the element has infinite order.

For a group written additively, we use multiples:

\[
ka=\underbrace{a+\cdots+a}_{k\text{ times}}
\]

and find the smallest positive integer \(k\) such that \(ka=0\).

Examples in the additive group \(\mathbb{Z}_6\):

- The element \([0]\) has order 1 because \([0]=[0]\).
- The element \([2]\) has order 3 because \(3[2]=[6]=[0]\), whereas \([2]\ne[0]\) and \(2[2]=[4]\ne[0]\).
- The element \([1]\) has order 6.

The order of an element helps understand the period of repeated operations, such as wrap-around states or repeated transformations.

## 13. Solving equations in a group

Inverses allow solving equations of simple forms without requiring the operation to be commutative.

Consider the equation:

\[
a*x=b
\]

Multiply on the left by \(a^{-1}\):

\[
a^{-1}*(a*x)=a^{-1}*b
\]

Use associativity:

\[
(a^{-1}*a)*x=a^{-1}*b
\]

It follows that:

\[
\boxed{x=a^{-1}*b}
\]

Similarly, for the equation:

\[
x*a=b
\]

multiply on the right by \(a^{-1}\):

\[
\boxed{x=b*a^{-1}}
\]

In a non-commutative group, the two formulas differ in the placement of the inverse. One must not arbitrarily write \(a^{-1}*b=b*a^{-1}\).

For example, in a permutation group, if \(\sigma\circ\tau=\rho\), we solve:

\[
\tau=\sigma^{-1}\circ\rho
\]

The order of composition is preserved. This rule also appears in groups of invertible matrices: the equation \(AX=B\) has the unique solution \(X=A^{-1}B\), while \(XA=B\) has the solution \(X=BA^{-1}\).

## 14. Subgroups

A subset \(H\subseteq G\) is a **subgroup** if \(H\) is also a group under the operation inherited from \(G\). Notation:

\[
H\le G
\]

To test whether a nonempty subset \(H\) is a subgroup, we can use the criterion:

\[
\forall a,b\in H,\quad a*b^{-1}\in H
\]

This criterion is equivalent to \(H\) being closed under the operation, containing the identity, and containing inverses. In practice, note that the operation of \(H\) is precisely the operation already defined on \(G\).

For example, the set of even integers:

\[
2\mathbb{Z}=\{\ldots,-4,-2,0,2,4,\ldots\}
\]

is a subgroup of \((\mathbb{Z},+)\):

- The difference of two even numbers is still even.
- This set is nonempty and contains 0.
- The additive inverse of an even number is still even.

Conversely, the set of positive integers is not a subgroup of \((\mathbb{Z},+)\), because it does not contain the identity 0 and does not contain the additive inverses of positive elements.

Subgroups allow decomposing a large group into smaller structures with the same operation.

## 15. How to check whether a structure is a group

When given a set \(G\) and an operation \(*\), check in sequence:

1. **Identify the domain:** is the set \(G\) nonempty and is the operation defined for every pair in \(G\)?
2. **Check closure:** does \(a*b\) always belong to \(G\)?
3. **Check associativity:** can \((a*b)*c=a*(b*c)\) be proven for all \(a,b,c\in G\)?
4. **Find the identity element:** is there an \(e\in G\) satisfying \(e*a=a*e=a\) for all \(a\)?
5. **Find inverses:** for each \(a\in G\), is there \(a^{-1}\in G\) such that both multiplication orders give \(e\)?
6. **Check commutativity if needed:** if \(a*b=b*a\) for all pairs, the group is Abelian.
7. **Use a counterexample when an axiom fails:** a single violating pair or triple suffices to conclude it is not a group.

One should not check a group merely by testing a few calculations. The axioms must hold for all elements belonging to the set under consideration.

## 16. Common mistakes

1. **Confusing a group with an Abelian group:** a group is not required to be commutative.
2. **Forgetting closure:** the operation might produce a result outside the chosen set.
3. **Confusing the identity with the number 1:** the identity depends on the operation; for addition it is 0.
4. **Assuming every element has a multiplicative inverse:** the inverse is always defined with respect to the group's operation.
5. **Confusing inverses with division:** in a permutation group or matrix group, the inverse is a transformation or matrix, not \(1/a\).
6. **Checking only one direction of the inverse:** both \(a*a^{-1}=e\) and \(a^{-1}*a=e\) are required by the definition of a group.
7. **Swapping order in a non-commutative group:** in general \(a*b\ne b*a\).
8. **Ignoring the underlying set:** integers with addition form a group, whereas nonnegative natural numbers with addition do not.
9. **Concluding from a few examples:** a few valid calculations do not prove that the axioms hold for all elements.

## Conclusion

A group is a nonempty set together with a binary operation satisfying closure, associativity, existence of an identity element, and each element having an inverse. Both the identity and inverses are unique; from the axioms we can deduce cancellation laws, the formula for the inverse of a product, and how to solve equations in a group. If the operation is also commutative, the group is called an Abelian group.

Examples such as integers with addition, residue classes modulo \(n\) with addition, invertible residue classes with multiplication, permutation groups, and groups of invertible matrices show that the same structure can appear across many different domains. Checking the underlying set correctly and verifying each axiom helps distinguish groups from similar structures that lack inverses or associativity. This is the foundation for studying algebraic structures and applying them in arithmetic, cryptography, graphs, and algorithms.

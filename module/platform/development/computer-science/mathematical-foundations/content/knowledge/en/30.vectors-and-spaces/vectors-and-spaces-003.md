# Vector spaces and defining axioms

In **Computer Science Mathematical Foundations**, vectors and vector spaces provide the mathematical language to represent high-dimensional data, system states, signals, images, solutions of systems of equations, and linear transformations. A vector is not merely a geometric arrow or a list of numbers; it is an element of a set equipped with two operations satisfying consistent rules.

A **vector space** is a set of objects that can be added together and multiplied by scalars. The operations must satisfy a system of axioms ensuring that familiar algebraic manipulations such as reordering addition, distributing, and grouping scalar multiplication are all valid.

This lesson defines a vector space over a field, states the eight axioms, derives key consequences, analyzes examples and counterexamples, and then introduces the test for whether a subset is a subspace.

## 1. A vector is not necessarily an arrow

In high-school geometry, we often visualize a vector as an arrow with length and direction. That perspective is useful, but it does not cover the full algebraic concept.

A vector can be:

- A tuple of numbers such as \((2,-1,4)\).
- A polynomial such as \(p(x)=1+3x-x^2\).
- A numerical matrix.
- A function belonging to a specified set of functions.
- A signal described by a sequence of values.

What these objects have in common is that we can define addition and scalar multiplication on them so that they obey the same system of rules.

Therefore, when studying vector spaces, what matters is the set of elements together with the two operations defined on that set, rather than the visual appearance of individual elements.

## 2. Field of scalars

A vector space is built over a **field** \(\mathbb{F}\). Elements of the field are used as **scalars**.

Commonly encountered fields:

- \(\mathbb{R}\): the field of real numbers.
- \(\mathbb{Q}\): the field of rational numbers.
- \(\mathbb{C}\): the field of complex numbers.
- \(\mathbb{F}_p\): the finite field with \(p\) elements when \(p\) is prime.

A field has addition and multiplication satisfying the familiar algebraic rules; every nonzero element has a multiplicative inverse. In the definition of a vector space, scalars must be taken from the same chosen field.

For example, \(\mathbb{R}^n\) is usually considered a vector space over \(\mathbb{R}\). We can also consider \(\mathbb{C}^n\) over \(\mathbb{C}\).

It is important to distinguish **scalars** from **vectors**. A scalar belongs to the field \(\mathbb{F}\), whereas a vector belongs to the set \(V\). Scalar multiplication takes an element of \(\mathbb{F}\) and an element of \(V\), and returns an element of \(V\).

## 3. Definition of a vector space

Let \(\mathbb{F}\) be a field and \(V\) be a nonempty set. We have two operations:

1. **Vector addition**:
   \[
   +:V\times V\rightarrow V.
   \]
   For \(u,v\in V\), the result \(u+v\) also belongs to \(V\).

2. **Scalar multiplication**:
   \[
   \cdot:\mathbb{F}\times V\rightarrow V.
   \]
   For \(a\in\mathbb{F}\) and \(v\in V\), the result \(av\) belongs to \(V\).

We call \(V\) a **vector space over \(\mathbb{F}\)** if these two operations satisfy the eight axioms below.

Closure is expressed directly in the mapping types of the two operations: adding two vectors must yield a vector, and multiplying a scalar by a vector must also yield a vector. If an operation produces a result outside \(V\), that structure is not a vector space.

## 4. The eight axioms of a vector space

For all \(u,v,w\in V\) and \(a,b\in\mathbb{F}\), the axioms consist of:

### Axioms for vector addition

**V1. Commutativity**

\[
u+v=v+u.
\]

Changing the order of two vectors does not change the sum.

**V2. Associativity**

\[
(u+v)+w=u+(v+w).
\]

Additions can be grouped in different ways without changing the result.

**V3. Existence of the zero vector**

There exists a vector \(0_V\in V\) such that:

\[
v+0_V=v
\]

for all \(v\in V\). This vector is called the **zero vector**.

**V4. Existence of the additive inverse**

For each \(v\in V\), there exists a vector \(-v\in V\) such that:

\[
v+(-v)=0_V.
\]

The vector \(-v\) is called the **additive inverse** of \(v\).

### Axioms involving scalar multiplication

**V5. Distributivity of a scalar over a vector sum**

\[
a(u+v)=au+av.
\]

**V6. Distributivity of a scalar sum over a vector**

\[
(a+b)v=av+bv.
\]

**V7. Associativity of scalar multiplication**

\[
a(bv)=(ab)v.
\]

One can multiply a vector by \(b\) and then multiply the result by \(a\), or multiply the two scalars first.

**V8. Multiplicative identity scalar**

\[
1_{\mathbb F}v=v.
\]

Multiplying a vector by the multiplicative identity of the field does not change the vector.

These equalities must hold for all quantified elements, not merely for a few examples. This is what distinguishes an algebraic proof from testing a few special cases.

## 5. Why do the axioms matter?

The eight axioms ensure that vector addition forms an abelian (commutative) group, while scalar multiplication is compatible with the field structure.

Because of this, we can:

- Drop parentheses or change order when adding multiple vectors.
- Have a unique additive identity element.
- Subtract vectors by adding the additive inverse.
- Distribute and simplify linear expressions.
- Combine multiple scalar multiplications consistently.

For example, the expression:

\[
a(u+v)+bu
\]

can be transformed into:

\[
a\cdot u+a\cdot v+b\cdot u=(a+b)\cdot u+a\cdot v.
\]

These manipulations rely on V1, V2, V5, and V6. If one axiom is missing, a familiar manipulation rule may no longer be valid.

## 6. Algebraic consequences derived from the axioms

Several properties do not need to be listed as separate axioms because they can be proved from the eight axioms.

### The zero vector is unique

Suppose both \(0_V\) and \(0'_V\) are zero vectors. Then:

\[
0_V=0_V+0'_V=0'_V.
\]

Thus the zero vector is unique.

### The additive inverse is unique

Suppose both \(w_1,w_2\) are additive inverses of \(v\). Then:

\[
\begin{aligned}
w_1
&=w_1+0_V\\
&=w_1+(v+w_2)\\
&=(w_1+v)+w_2\\
&=0_V+w_2\\
&=w_2.
\end{aligned}
\]

Thus each vector has a unique additive inverse.

### Multiplication by the scalar 0

\[
\boxed{0_{\mathbb F}v=0_V}.
\]

Indeed:

\[
(0_{\mathbb F}+0_{\mathbb F})v
=0_{\mathbb F}v+0_{\mathbb F}v.
\]

The left-hand side equals \(0_{\mathbb F}v\). Adding the additive inverse of \(0_{\mathbb F}v\) to both sides yields \(0_{\mathbb F}v=0_V\).

### Multiplying the zero vector by a scalar

\[
\boxed{a0_V=0_V}.
\]

From V5:

\[
a(0_V+0_V)=a0_V+a0_V.
\]

The left-hand side equals \(a0_V\). Canceling \(a0_V\) on both sides using its additive inverse gives \(a0_V=0_V\).

### Multiplying by the opposite

\[
\boxed{(-a)v=-(av)},\qquad
\boxed{a(-v)=-(av)}.
\]

These identities follow from distributivity and the uniqueness of the additive inverse.

In particular:

\[
(-1_{\mathbb F})v=-v.
\]

## 7. Example 1: The space \(\mathbb{R}^n\)

Consider:

\[
\mathbb{R}^n=
\{(x_1,x_2,\ldots,x_n)\mid x_i\in\mathbb{R}\}.
\]

Define component-wise addition:

\[
(x_1,\ldots,x_n)+(y_1,\ldots,y_n)
=
(x_1+y_1,\ldots,x_n+y_n),
\]

and scalar multiplication:

\[
a(x_1,\ldots,x_n)
=
(ax_1,\ldots,ax_n).
\]

The zero vector is:

\[
0_{\mathbb R^n}=(0,\ldots,0),
\]

and the additive inverse of \(v=(x_1,\ldots,x_n)\) is:

\[
-v=(-x_1,\ldots,-x_n).
\]

The axioms hold because real number addition and multiplication satisfy the corresponding rules in each coordinate. Therefore \(\mathbb{R}^n\) is a vector space over \(\mathbb{R}\).

### Calculation example in \(\mathbb{R}^3\)

Given:

\[
u=(1,2,-1),\qquad v=(3,0,4).
\]

Then:

\[
u+v=(4,2,3).
\]

With \(a=2\):

\[
2u=(2,4,-2).
\]

We have:

\[
2(u+v)=(8,4,6)=2u+2v,
\]

illustrating the distributive axiom V5.

## 8. Example 2: Polynomial space

Denote \(\mathcal P_n(\mathbb R)\) as the set of real polynomials of degree at most \(n\):

\[
\mathcal P_n(\mathbb R)
=
\{a_0+a_1x+\cdots+a_nx^n\mid a_i\in\mathbb R\}.
\]

Use ordinary polynomial addition and multiply each coefficient by a real scalar. The sum of two polynomials of degree at most \(n\) still has degree at most \(n\); multiplying by a scalar also does not create terms of degree higher than \(n\).

The zero polynomial:

\[
0(x)=0+0x+\cdots+0x^n.
\]

The additive inverse of \(p(x)\) is \(-p(x)\). The remaining axioms are inherited from real number addition and multiplication on each coefficient. Thus \(\mathcal P_n(\mathbb R)\) is a vector space over \(\mathbb R\).

Example with \(n=2\):

\[
p(x)=1+2x-x^2,\qquad
q(x)=3-x+4x^2.
\]

We have:

\[
p(x)+q(x)=4+x+3x^2,
\]

which still belongs to \(\mathcal P_2(\mathbb R)\).

## 9. Example 3: Matrix space

The set of all \(m\times n\) matrices over a field \(\mathbb F\), denoted:

\[
M_{m\times n}(\mathbb F),
\]

is a vector space over \(\mathbb F\) under matrix addition and element-wise scalar multiplication.

The zero vector in this case is the zero matrix whose entries are all 0. The additive inverse of \(A\) is \(-A\).

Example:

\[
A=
\begin{bmatrix}
1&2\\
0&-1
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
3&0\\
4&2
\end{bmatrix}.
\]

Then:

\[
A+B=
\begin{bmatrix}
4&2\\
4&1
\end{bmatrix}.
\]

Addition and scalar multiplication are carried out entry-wise, so the axioms are inherited from the field \(\mathbb F\).

## 10. Example 4: Function space

Let \(S\) be any set and consider the set of all functions from \(S\) to \(\mathbb R\):

\[
\mathcal F(S,\mathbb R)=\{f\mid f:S\rightarrow\mathbb R\}.
\]

Define pointwise addition and scalar multiplication:

\[
(f+g)(x)=f(x)+g(x),
\]

\[
(af)(x)=a f(x).
\]

The zero function is the function that always returns 0:

\[
0(x)=0\quad\text{for all }x\in S.
\]

The additive inverse of \(f\) is the function \((-f)(x)=-f(x)\). The axioms hold at every \(x\) by the properties of real numbers. Therefore this set of functions is a vector space.

This example shows that a vector need not be a tuple of numbers with finitely many coordinates. A function can also be a vector if the operations are defined appropriately.

## 11. Counterexamples: Sets that are not vector spaces

Checking the axioms helps detect structures that are not vector spaces. Just one failing axiom is enough to refute it.

### Positive real numbers with ordinary operations

The set \(\mathbb R_{>0}\) is not a vector space over \(\mathbb R\), because:

- It does not contain 0, so it has no additive identity.
- It does not contain the additive inverse of a positive number.
- Multiplying by the scalar 0 yields 0, which lies outside the set.

### Nonzero vectors in \(\mathbb R^2\)

The set:

\[
V=\mathbb R^2\setminus\{(0,0)\}
\]

is not a vector space because it does not contain the zero vector. Moreover, for \(v\ne0\), multiplying \(0v\) yields the zero vector, which lies outside \(V\).

### A line not passing through the origin

Consider the set:

\[
W=\{(x,y)\in\mathbb R^2\mid x+y=1\}.
\]

This set does not contain \((0,0)\), so it cannot be a vector space under the usual operations. It is also not closed under scalar multiplication: if \(w\in W\), then \(0w=(0,0)\notin W\).

### Polynomials of degree exactly 2

The set of polynomials of degree exactly 2 is not closed under addition or scalar multiplication. For instance:

\[
p(x)=x^2,\qquad q(x)=-x^2
\]

both have degree 2, yet \(p+q=0\) does not have degree 2. Multiplying \(p\) by the scalar 0 also gives the zero polynomial. Hence this set is not a vector space.

## 12. Subspaces

A subset \(W\subseteq V\) is called a **subspace** if \(W\) itself, with the operations inherited from \(V\), is also a vector space over the same field \(\mathbb F\).

Instead of rechecking all eight axioms, we can use the **subspace test**. For \(W\subseteq V\), if:

1. \(W\) is nonempty.
2. For all \(u,v\in W\), we have \(u+v\in W\).
3. For all \(a\in\mathbb F\) and \(v\in W\), we have \(av\in W\).

then \(W\) is a subspace.

Because \(W\) is nonempty, there exists \(w\in W\). Closure under scalar multiplication gives \(0w=0_V\in W\), so \(W\) contains the zero vector. Closure under multiplication by \(-1\) gives \(-v\in W\). The remaining axioms are inherited from \(V\).

The three conditions can be combined into the test: \(W\ne\varnothing\) and for all \(u,v\in W\), \(a,b\in\mathbb F\), we have:

\[
a\cdot u+b\cdot v\in W.
\]

## 13. Example of checking a subspace

Consider the set:

\[
W=\{(x,y,z)\in\mathbb R^3\mid x+y+z=0\}.
\]

We check:

**Step 1 — Nonempty.**

\[
(0,0,0)\in W
\]

since \(0+0+0=0\).

**Step 2 — Closed under addition.**

Let \(u=(x_1,y_1,z_1)\) and \(v=(x_2,y_2,z_2)\) belong to \(W\). Then:

\[
x_1+y_1+z_1=0,\quad
x_2+y_2+z_2=0.
\]

Their sum has coordinate sum:

\[
(x_1+x_2)+(y_1+y_2)+(z_1+z_2)=0.
\]

Thus \(u+v\in W\).

**Step 3 — Closed under scalar multiplication.**

For \(a\in\mathbb R\):

\[
a x_1+a y_1+a z_1
=a(x_1+y_1+z_1)=0.
\]

Thus \(au\in W\).

Since it passes the subspace test, \(W\) is a subspace of \(\mathbb R^3\).

Conversely, the set:

\[
U=\{(x,y,z)\in\mathbb R^3\mid x+y+z=1\}
\]

is not a subspace because it does not contain the zero vector.

## 14. Linear combinations and span

An expression of the form:

\[
a_1v_1+a_2v_2+\cdots+a_kv_k
\]

is called a **linear combination** of the vectors \(v_1,\ldots,v_k\), with coefficients \(a_i\in\mathbb F\).

The set of all linear combinations of the given vectors is the **span**:

\[
\operatorname{span}\{v_1,\ldots,v_k\}
=
\left\{
\sum_{i=1}^k a_iv_i
\mid a_i\in\mathbb F
\right\}.
\]

The span is always the smallest subspace containing the given vectors. It contains the zero vector (by choosing all coefficients equal to 0), and is closed under addition and scalar multiplication.

For example in \(\mathbb R^2\), with \(v=(1,2)\):

\[
\operatorname{span}\{v\}
=
\{(a,2a)\mid a\in\mathbb R\}.
\]

This is the line passing through the origin in the direction of \(v\). Every vector on the line is a scalar multiple of \(v\).

This concept shows that the vector space axioms form the foundation for describing solution sets and the directions that can be generated from a set of basis vectors.

## 15. Role of the scalar field

The same set of elements and the same addition can yield different vector spaces when the scalar field is changed.

For example, \(\mathbb C\) is a vector space over \(\mathbb C\) of dimension 1. However, if only real scalars are allowed, \(\mathbb C\) can be viewed as a vector space over \(\mathbb R\) of dimension 2, since every complex number has the form:

\[
z=a+bi,\qquad a,b\in\mathbb R.
\]

Similarly, \(\mathbb R^2\) is a two-dimensional vector space over \(\mathbb R\), but if viewed as a vector space over \(\mathbb Q\), its structure and dimension change.

Therefore, the statement “\(V\) is a vector space” needs to specify the scalar field being used.

## 16. Applications in computer science

### Representing high-dimensional data

A numerical record can be represented by a vector in \(\mathbb R^n\). Addition and scalar multiplication help model feature aggregation, normalization, and linear transformations.

### Image and signal processing

A fixed-size grayscale image can be viewed as a vector of pixel values. The set of images of the same size forms a vector space if pixel-wise addition and scalar multiplication are used.

### Systems of linear equations

The solution set of a homogeneous linear system \(Ax=0\) is a subspace of \(\mathbb R^n\). If the system has a nonzero right-hand side, the solution set, when nonempty, is generally an affine space, not necessarily a subspace.

### Machine learning

Features, model weights, and embeddings are often represented as vectors. Linear transformations such as \(x\mapsto Ax\) rely on the vector space structure for analysis and computation.

### Computer graphics

Positions, directions, and transformations in two- or three-dimensional space are represented using vectors. The axioms ensure that addition and scalar multiplication are used consistently.

## 17. Procedure for checking whether a structure is a vector space

When encountering a set together with operations, follow this order:

1. **Identify the field:** are scalars taken from \(\mathbb R\), \(\mathbb C\), \(\mathbb Q\), or another field?
2. **State the operations explicitly:** how are addition and scalar multiplication defined?
3. **Check closure:** do the results always lie in the set?
4. **Check addition:** commutativity, associativity, existence of a zero vector and additive inverses.
5. **Check scalar multiplication:** the two distributivities, associativity, and the identity scalar.
6. **Look for a counterexample if in doubt:** a single violating case suffices to conclude it is not a vector space.
7. **If it is a subset:** use the subspace test to shorten the proof.

When proving an axiom, one must use the exact definitions of the given operations. One cannot assume addition or scalar multiplication are the usual operations if the problem defines them differently.

## 18. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Assuming every set of tuples is a vector space | It must have two operations and they must satisfy all the axioms. |
| Omitting the scalar field | A vector space is always considered over a specific field. |
| Confusing vectors with scalars | Vectors belong to \(V\); scalars belong to \(\mathbb F\). |
| Checking only closure | Closure is necessary but not sufficient; the other axioms must also hold. |
| Forgetting the zero vector | Every vector space contains a unique zero vector. |
| Thinking a set not containing the origin can still be a subspace | Every subspace must contain the zero vector of the parent space. |
| Confusing scalar multiplication with the dot product | Scalar multiplication takes a scalar and a vector; the dot product is a different operation. |
| Thinking any line in the plane is a subspace | Only a line passing through the origin is a subspace under the usual operations. |
| Thinking every solution set of a linear system is a subspace | A homogeneous system has a subspace as its solution set; a non-homogeneous system usually gives an affine set. |
| Proving by a few individual examples | Axioms must hold for all quantified elements. |

## 19. Self-check

**Question 1.** On what algebraic objects is a vector space defined?

**Hint:** A set \(V\), a scalar field \(\mathbb F\), vector addition, and scalar multiplication.

**Question 2.** Into what groups can the eight axioms be divided?

**Hint:** Four axioms for vector addition and four axioms involving scalar multiplication.

**Question 3.** Why is the zero vector unique?

**Hint:** If there are two elements that are both additive identities, use associativity and the identity property to prove they are equal.

**Question 4.** What does \(0_{\mathbb F}v\) equal?

**Hint:** It equals the zero vector \(0_V\).

**Question 5.** Is the set \(\mathbb R^2\setminus\{(0,0)\}\) a vector space over \(\mathbb R\)?

**Hint:** No, because it lacks the zero vector and is not closed under multiplication by the scalar 0.

**Question 6.** Is the set \(\{(x,y,z)\mid x+y+z=0\}\) a subspace of \(\mathbb R^3\)?

**Hint:** Yes. Prove it contains the zero vector and is closed under addition and scalar multiplication.

**Question 7.** Why is the set \(\{(x,y,z)\mid x+y+z=1\}\) not a subspace?

**Hint:** It does not contain the zero vector.

**Question 8.** What is the span of a set of vectors?

**Hint:** The set of all linear combinations of those vectors; it is the smallest subspace containing them.

**Question 9.** Why must the scalar field be specified when defining a vector space?

**Hint:** The same set and addition can yield different vector structures when different scalar fields are chosen.

## 20. Connection to upcoming topics

Vector spaces abstract the familiar operations on tuples of numbers, polynomials, matrices, and functions. The eight axioms specify the necessary algebraic rules; from them we deduce the uniqueness of the zero vector and additive inverses, while building the concepts of subspaces, linear combinations, and span.

In computer science, this structure underpins linear algebra, high-dimensional data processing, graphics, signal processing, and machine learning. When analyzing a structure, state the scalar field and operations first, then verify the axioms or use the subspace test to prove it accurately.

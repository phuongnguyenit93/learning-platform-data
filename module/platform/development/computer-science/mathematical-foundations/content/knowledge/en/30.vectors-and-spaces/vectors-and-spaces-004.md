# Subspaces and subspace tests

## 1. What is a subspace?

Let \(V\) be a vector space over a field \(\mathbb F\), such as \(\mathbb R\) or \(\mathbb C\). A subset \(W\subseteq V\) is called a **subspace** of \(V\) if \(W\) itself, with vector addition and scalar multiplication inherited from \(V\), is also a vector space.

The notation \(W\le V\) is often used to indicate that \(W\) is a subspace of \(V\).

A subspace must preserve the algebraic rules of the ambient space. One cannot define a new vector addition or scalar multiplication when checking whether a subset is a subspace.

Familiar examples:

- \(\{0\}\), consisting only of the zero vector, is always a subspace.
- All of \(V\) is a subspace of itself.
- In \(\mathbb R^2\), every line passing through the origin is a subspace.
- In \(\mathbb R^3\), every plane passing through the origin is a subspace.

A line or plane not passing through the origin is generally not a subspace, because it does not contain the zero vector.

## 2. Subspace test criterion

To check whether \(W\subseteq V\) is a subspace, we use the following criterion.

**Subspace criterion theorem.** A set \(W\) is a subspace of \(V\) if and only if:

1. \(W\) is nonempty.
2. For all \(u,v\in W\) and all \(\alpha,\beta\in\mathbb F\), we have
   \[
   \boxed{\alpha u+\beta v\in W.}
   \]

The second condition is called **closure under linear combinations**.

This criterion packages the requirements for the zero vector, addition, and scalar multiplication into a single condition.

### 2.1. Why does this criterion hold?

If \(W\) is a subspace, then \(W\) is nonempty. For \(u,v\in W\), by closure under scalar multiplication, \(\alpha u,\beta v\in W\); by closure under addition, \(\alpha u+\beta v\in W\).

Conversely, suppose \(W\) is nonempty and closed under linear combinations. Pick \(u\in W\). Taking \(\alpha=\beta=0\), we get

\[
0u+0u=0\in W.
\]

For \(u,v\in W\), choosing \(\alpha=\beta=1\) gives \(u+v\in W\). For \(u\in W\) and \(c\in\mathbb F\), choosing \(\alpha=c,\beta=0\) gives \(cu\in W\). In particular, choosing \(c=-1\) gives \(-u\in W\).

The operations on \(W\) are inherited from \(V\), so the associative, commutative, and distributive properties that hold in \(V\) also hold when restricted to \(W\). Since \(W\) contains the zero vector and is closed under the required operations, \(W\) is a vector space, i.e., a subspace of \(V\).

### 2.2. Practical testing procedure

When a problem gives a set \(W\) via conditions or equations, one can follow this order:

1. Identify the ambient space \(V\) and the scalar field \(\mathbb F\).
2. Check whether \(W\) contains the zero vector. If not, immediately conclude \(W\) is not a subspace.
3. Take two arbitrary vectors \(u,v\in W\).
4. Take two arbitrary scalars \(\alpha,\beta\in\mathbb F\).
5. Substitute \(\alpha u+\beta v\) into the condition describing \(W\), and prove it still belongs to \(W\).
6. Conclude according to the subspace criterion.

In step 2, checking \(0\in W\) is a quick elimination test. However, merely containing the zero vector is not sufficient to conclude it is a subspace; closure must still be verified.

## 3. Examples: lines and planes in coordinate space

### 3.1. Line passing through the origin

Consider the set

\[
W=\{(x,y)\in\mathbb R^2:y=2x\}.
\]

Take \(u=(x_1,2x_1)\) and \(v=(x_2,2x_2)\) in \(W\). For \(\alpha,\beta\in\mathbb R\),

\[
\begin{aligned}
\alpha u+\beta v
&=(\alpha x_1+\beta x_2,\,
2\alpha x_1+2\beta x_2)\\
&=(t,2t),
\end{aligned}
\]

where \(t=\alpha x_1+\beta x_2\). The new vector still satisfies \(y=2x\), so it belongs to \(W\). The set also contains \((0,0)\). Therefore \(W\) is a subspace of \(\mathbb R^2\).

We can write

\[
W=\{t(1,2):t\in\mathbb R\}
=\operatorname{span}\{(1,2)\}.
\]

It is a one-dimensional subspace.

### 3.2. Plane passing through the origin

Consider

\[
W=\{(x,y,z)\in\mathbb R^3:x+2y-z=0\}.
\]

Take \(u=(x_1,y_1,z_1)\) and \(v=(x_2,y_2,z_2)\) in \(W\). Then

\[
x_1+2y_1-z_1=0,\qquad
x_2+2y_2-z_2=0.
\]

For \(\alpha,\beta\in\mathbb R\), we have

\[
\begin{aligned}
&(\alpha x_1+\beta x_2)
+2(\alpha y_1+\beta y_2)
-(\alpha z_1+\beta z_2)\\
&=\alpha(x_1+2y_1-z_1)
+\beta(x_2+2y_2-z_2)\\
&=0.
\end{aligned}
\]

Thus the linear combination still belongs to \(W\), and \(W\) is a subspace.

Solving the equation for \(z\), we have \(z=x+2y\). Therefore

\[
\begin{aligned}
(x,y,z)
&=(x,y,x+2y)\\
&=x(1,0,1)+y(0,1,2).
\end{aligned}
\]

It follows that

\[
W=\operatorname{span}\{(1,0,1),(0,1,2)\}.
\]

The two spanning vectors are linearly independent, so they form a basis of \(W\). Hence \(\dim W=2\), matching the fact that \(W\) is a plane through the origin in \(\mathbb R^3\).

## 4. Counterexamples: sets that are not subspaces

To prove a set is not a subspace, it suffices to show one required condition is violated. Usually the fastest way is to check the zero vector or find a pair of vectors whose sum does not belong to the set.

### 4.1. Line not passing through the origin

Consider

\[
S=\{(x,y)\in\mathbb R^2:y=2x+1\}.
\]

The zero vector \((0,0)\) does not belong to \(S\), since \(0\ne2\cdot0+1\). Therefore \(S\) is not a subspace.

This is an affine line. It can be the solution set of a non-homogeneous linear equation, but not a subspace.

### 4.2. Solution set of a non-homogeneous equation

Consider

\[
S=\{(x,y)\in\mathbb R^2:2x-y=3\}.
\]

At \((0,0)\), the left-hand side equals 0 rather than 3. Since \(0\notin S\), the solution set is not a subspace.

Conversely, if the equation is \(2x-y=0\), the solution set contains the zero vector and is closed under linear combinations, so it is a subspace.

### 4.3. Set containing the zero vector but not closed under addition

Consider the union of the two coordinate axes in \(\mathbb R^2\):

\[
S=\{(x,y)\in\mathbb R^2:xy=0\}.
\]

This set contains \((0,0)\), and also contains \(u=(1,0)\) and \(v=(0,1)\). However,

\[
u+v=(1,1)
\]

does not belong to \(S\), since \(1\cdot1\ne0\). Thus \(S\) is not a subspace.

This example shows that containing the zero vector is only a necessary condition, not a sufficient condition.

### 4.4. Not closed under scalar multiplication

Consider the half-plane

\[
S=\{(x,y)\in\mathbb R^2:y\ge0\}.
\]

This set contains the zero vector and is closed under addition. However, \(u=(0,1)\in S\), while \(-1\cdot u=(0,-1)\notin S\). Therefore, \(S\) is not a subspace.

A subspace must be closed under all scalars in the field, including negative numbers.

## 5. Solution sets of systems of linear equations

An important source of subspaces is homogeneous systems of linear equations.

Given a matrix \(A\in\mathbb R^{m\times n}\). Consider the solution set

\[
W=\{x\in\mathbb R^n:Ax=0\}.
\]

This set is called the **null space** or **kernel** of the transformation \(x\mapsto Ax\).

If \(u,v\in W\), then \(Au=0\) and \(Av=0\). For \(\alpha,\beta\in\mathbb R\),

\[
A(\alpha u+\beta v)
=\alpha Au+\beta Av
=0.
\]

Thus \(\alpha u+\beta v\in W\), so \(W\) is a subspace of \(\mathbb R^n\).

### 5.1. Example of solving a homogeneous system

Consider the system

\[
\begin{cases}
x+2y-z=0,\\
2x+4y-2z=0.
\end{cases}
\]

The second equation is a multiple of the first equation, so the system has only one independent condition:

\[
z=x+2y.
\]

Every solution has the form

\[
(x,y,z)=x(1,0,1)+y(0,1,2).
\]

Therefore the solution space is

\[
W=\operatorname{span}\{(1,0,1),(0,1,2)\}.
\]

It has dimension 2.

### 5.2. Non-homogeneous systems

If \(Ax=0\) is replaced by

\[
Ax=b,\qquad b\ne0,
\]

the solution set (if nonempty) is generally not a subspace because it does not contain the zero vector. If \(x_0\) is a particular solution, every solution has the form

\[
x=x_0+v,\qquad v\in\ker A.
\]

Therefore, the solution set of a non-homogeneous system is an affine set parallel to the subspace \(\ker A\), rather than that subspace itself.

## 6. Span

Given vectors \(v_1,\ldots,v_k\in V\). Their **span** is the set of all linear combinations:

\[
\boxed{
\operatorname{span}\{v_1,\ldots,v_k\}
=
\left\{
\sum_{i=1}^{k}a_iv_i:
a_i\in\mathbb F
\right\}.
}
\]

The span is always a subspace of \(V\). It is the smallest subspace containing all of the vectors \(v_1,\ldots,v_k\).

If \(W\) is a subspace and contains the vectors \(v_1,\ldots,v_k\), then every linear combination of them also belongs to \(W\). Therefore

\[
\operatorname{span}\{v_1,\ldots,v_k\}\subseteq W.
\]

### 6.1. Example in \(\mathbb R^3\)

Given

\[
v_1=(1,1,0),\qquad v_2=(0,1,1).
\]

The span is

\[
W=\{a(1,1,0)+b(0,1,1):a,b\in\mathbb R\}.
\]

Written in coordinates:

\[
W=\{(a,a+b,b):a,b\in\mathbb R\}.
\]

Setting \((x,y,z)=(a,a+b,b)\), we have \(y=x+z\). Hence,

\[
W=\{(x,y,z)\in\mathbb R^3:y-x-z=0\}.
\]

The span of these two vectors is a plane passing through the origin.

### 6.2. Recognizing from spanning vectors

If a problem gives \(W\) as a span, we do not need to recheck each closure property: by definition, a span is always a subspace.

To find the dimension, we check whether the spanning vectors are linearly independent. If the spanning vectors are dependent, redundant vectors can be removed while preserving the same space.

## 7. Kernel and image of a linear map

Let \(T:V\to U\) be a linear map, meaning

\[
T(\alpha u+\beta v)
=\alpha T(u)+\beta T(v).
\]

Two important sets associated with \(T\) are:

- **Kernel**:
  \[
  \ker T=\{v\in V:T(v)=0\}.
  \]
- **Image**:
  \[
  \operatorname{im}T=\{T(v):v\in V\}\subseteq U.
  \]

Both are subspaces:

- If \(u,v\in\ker T\), then
  \[
  T(\alpha u+\beta v)
  =\alpha T(u)+\beta T(v)=0.
  \]
  Hence \(\alpha u+\beta v\in\ker T\).
- If \(y_1=T(u)\) and \(y_2=T(v)\) belong to \(\operatorname{im}T\), then
  \[
  \alpha y_1+\beta y_2
  =\alpha T(u)+\beta T(v)
  =T(\alpha u+\beta v),
  \]
  so that combination still belongs to \(\operatorname{im}T\).

The kernel is a subspace of the domain \(V\); the image is a subspace of the codomain \(U\). Notice that they lie in two different spaces.

For a linear map represented by a matrix \(A\), we have

\[
\ker T=\{x:Ax=0\},\qquad
\operatorname{im}T=\{Ax:x\in\mathbb R^n\}.
\]

The kernel is the solution space of the homogeneous system; the image is the column space of the matrix.

## 8. Intersection, sum, and union of subspaces

Let \(U,W\) be two subspaces of the same vector space \(V\).

### 8.1. Intersection is always a subspace

The intersection

\[
U\cap W=\{v:v\in U\text{ and }v\in W\}
\]

is always a subspace. Indeed, both \(U\) and \(W\) contain the zero vector. If \(u,v\in U\cap W\), then they belong to both \(U\) and \(W\). Since each set is closed under linear combinations, \(\alpha u+\beta v\) also belongs to both sets, and hence belongs to the intersection.

This argument extends to the intersection of any family of subspaces.

### 8.2. Sum of two subspaces

The sum of \(U\) and \(W\) is defined by

\[
\boxed{
U+W=\{u+w:u\in U,\ w\in W\}.
}
\]

This is also a subspace. It is the smallest subspace containing both \(U\) and \(W\).

For example, in \(\mathbb R^3\), if \(U\) is the \(x\)-axis and \(W\) is the \(y\)-axis, then \(U+W\) is the \(xy\)-plane.

### 8.3. Union is not necessarily a subspace

The union \(U\cup W\) is in general not a subspace. For instance, take the two coordinate axes:

\[
U=\{(x,0):x\in\mathbb R\},\qquad
W=\{(0,y):y\in\mathbb R\}.
\]

We have \((1,0)\in U\) and \((0,1)\in W\), yet the sum \((1,1)\notin U\cup W\). Therefore the union is not closed under addition.

For two subspaces, there is an exact criterion:

\[
\boxed{
U\cup W\text{ is a subspace}
\iff U\subseteq W\text{ or }W\subseteq U.
}
\]

If one contains the other, the union is simply the larger subspace. If neither contains the other, pick \(u\in U\setminus W\) and \(w\in W\setminus U\). If \(u+w\in U\), then \(w=(u+w)-u\in U\), a contradiction. If \(u+w\in W\), then \(u=(u+w)-w\in W\), also a contradiction. Hence the union is not closed under addition.

## 9. Subspaces and dimension

If \(V\) is finite-dimensional and \(W\le V\), then

\[
\boxed{\dim W\le\dim V.}
\]

If \(\dim W=\dim V\), we have \(W=V\). This is a useful way to prove two subspaces are equal: prove \(W\subseteq U\), and then prove \(\dim W=\dim U\).

For two finite-dimensional subspaces, the dimension formula for their sum is

\[
\boxed{
\dim(U+W)
=\dim U+\dim W-\dim(U\cap W).
}
\]

This formula adjusts for the intersection being counted twice when adding the dimensions of \(U\) and \(W\).

For example, in \(\mathbb R^3\), two distinct planes through the origin intersect in a line through the origin. Therefore:

\[
\dim(U+W)=2+2-1=3,
\]

so their sum is all of \(\mathbb R^3\).

## 10. Procedure for solving subspace problems

When encountering a subset described by equations, parameters, or spanning vectors, choose the appropriate approach:

| Description form | Approach |
|---|---|
| Set given by conditions/equations | Check the zero vector and closure under linear combinations |
| Set given as a span | Conclude immediately that it is a subspace |
| Solution set of \(Ax=0\) | Recognize this as the kernel, hence a subspace |
| Solution set of \(Ax=b\), \(b\ne0\) | Check the zero vector; if solutions exist it is typically an affine set |
| Kernel or image of a linear map | Use the linearity of the map to prove closure |
| Intersection or sum of subspaces | Use the definition and closure |
| Union of two subspaces | Only a subspace when one set contains the other |

A rigorous solution should clearly state the ambient space, the scalar field, and why the set under consideration satisfies or violates the criterion.

## 11. Common mistakes

- **Checking only that the zero vector is contained:** this is a necessary condition, not sufficient. Closure under linear combinations must be checked.
- **Confusing an affine line with a subspace:** a line not passing through the origin does not contain the zero vector.
- **Forgetting negative scalars:** a set may be closed under addition yet not closed under multiplication by all real numbers.
- **Confusing homogeneous and non-homogeneous equations:** the solution set of \(Ax=0\) is a subspace; the solution set of \(Ax=b\) with \(b\ne0\), if nonempty, is an affine set.
- **Assuming the union of two subspaces is always a subspace:** the union is a subspace only when one space contains the other.
- **Confusing kernel and image:** the kernel lies in the domain; the image lies in the codomain.
- **Checking individual spanning vectors instead of recognizing a span:** every span is a subspace by definition.

## 12. Self-check exercises

**Exercise 1.** Consider \(W=\{(x,y,z)\in\mathbb R^3:x-y+2z=0\}\). Prove \(W\) is a subspace and find a spanning set.

**Exercise 2.** Consider \(S=\{(x,y)\in\mathbb R^2:x+y=1\}\). Explain why \(S\) is not a subspace.

**Exercise 3.** Consider \(S=\{(x,y)\in\mathbb R^2:xy=0\}\). This set contains the zero vector; find two vectors proving \(S\) is not closed under addition.

**Exercise 4.** Let \(A\) be an \(m\times n\) matrix. Prove that the solution set of \(Ax=0\) is a subspace of \(\mathbb R^n\).

**Exercise 5.** Let \(U,W\) be two subspaces of \(V\). Prove \(U\cap W\) and \(U+W\) are subspaces.

**Exercise 6.** Two subspaces \(U,W\) both have dimension 2 and \(\dim(U\cap W)=1\). Compute \(\dim(U+W)\).

**Exercise 7.** A set \(S\subseteq\mathbb R^2\) contains \((0,0)\), is closed under addition, but is not closed under scalar multiplication. Can we conclude \(S\) is a subspace? Explain.

**Check answers:**

- Exercise 1: It is a homogeneous linear equation, so the solution set is a subspace. Solving \(y=x+2z\), we get
  \[
  (x,y,z)=x(1,1,0)+z(0,2,1),
  \]
  so \(W=\operatorname{span}\{(1,1,0),(0,2,1)\}\).

- Exercise 2: \((0,0)\notin S\), since \(0+0\ne1\). Hence \(S\) is not a subspace.

- Exercise 3: Choose \(u=(1,0)\), \(v=(0,1)\). Both belong to \(S\), yet \(u+v=(1,1)\notin S\).

- Exercise 4: If \(Au=Av=0\), then for all \(\alpha,\beta\),
  \[
  A(\alpha u+\beta v)=\alpha Au+\beta Av=0.
  \]
  The solution set contains the zero vector and is closed under linear combinations.

- Exercise 5: The intersection contains the zero vector and is closed because both sets are closed. The sum contains the zero vector; if \(x=u_1+w_1\), \(y=u_2+w_2\), then
  \[
  \alpha x+\beta y
  =(\alpha u_1+\beta u_2)+(\alpha w_1+\beta w_2)\in U+W.
  \]

- Exercise 6:
  \[
  \dim(U+W)=2+2-1=3.
  \]

- Exercise 7: No. Closure under scalar multiplication by all scalars is required; merely containing the zero vector and being closed under addition is not enough.

A subset is a subspace when it preserves the linear structure of the ambient space: containing the zero vector and being closed under all linear combinations. This criterion helps quickly check lines, planes, solution sets of homogeneous systems, spans, kernels, images, and operations between subspaces.

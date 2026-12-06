# Linear transformations and linearity preservation

A vector transformation can rotate, scale, project, or change coordinate systems. To describe these transformations algebraically, we use a **linear map**: a function between two vector spaces that preserves vector addition and scalar multiplication. Thanks to those two rules, a linear map automatically preserves all linear combinations, sends the zero vector to the zero vector, and maps subspaces to subspaces.

Linear maps are the foundation of matrices, systems of linear equations, coordinate transformations, computer graphics, signal processing, and machine learning. This lesson belongs to the **Vectors and Vector Spaces** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where algebraic structures help model and reason about transformations. We will define linear maps, explore kernels and images, represent them via matrices, and distinguish properties that are always preserved from properties that are preserved only under additional conditions.

## 1. Definition of a linear map

Let `V` and `W` be two vector spaces over the same scalar field `F` (usually `R` or `C`). A function:

\[
T:V\to W
\]

is called a **linear map** (or *linear transformation*) if for all `u,v∈V` and all scalars `a,b∈F`:

\[
\boxed{T(u+v)=T(u)+T(v)}
\]

and:

\[
\boxed{T(av)=aT(v).}
\]

The first condition states that the map preserves addition; the second condition states that the map preserves scalar multiplication.

The two conditions can be combined into a single formula:

\[
\boxed{T(au+bv)=aT(u)+bT(v).}
\]

This is the most commonly used test: take any linear combination at the input; its image must equal the corresponding linear combination of the images.

### Basic example

The function `T:R²→R²` defined by:

\[
T(x,y)=(2x,2y)
\]

is linear. It multiplies every vector by 2:

\[
T(u+v)=2(u+v)=2u+2v=T(u)+T(v),
\]

and:

\[
T(au)=2(au)=a(2u)=aT(u).
\]

### Non-linear example: translation

Consider:

\[
S(x,y)=(x+1,y).
\]

We have `S(0,0)=(1,0)≠(0,0)`, so `S` is not linear. This is an affine transformation: it translates every point by the same vector.

## 2. Properties preserved directly

From the two linearity axioms, we deduce several properties without any additional assumptions.

### Preserving the zero vector

\[
T(0_V)=T(0_V+0_V)=T(0_V)+T(0_V).
\]

Subtracting `T(0_V)` from both sides:

\[
\boxed{T(0_V)=0_W.}
\]

Every linear map sends the origin of the domain to the origin of the codomain.

### Preserving additive inverses

Since `v+(-v)=0`, we have:

\[
T(v)+T(-v)=T(0)=0.
\]

Therefore:

\[
\boxed{T(-v)=-T(v).}
\]

### Preserving differences

\[
\boxed{T(u-v)=T(u)-T(v).}
\]

This result follows immediately from additivity and preservation of additive inverses.

### Preserving all finite linear combinations

For vectors `v₁,...,vₙ` and coefficients `a₁,...,aₙ`:

\[
\boxed{
T\left(\sum_{i=1}^{n}a_iv_i\right)
=\sum_{i=1}^{n}a_iT(v_i).
}
\]

We prove this by applying preservation of scalar multiplication to each term and preservation of addition repeatedly.

This is the core property: to know the image of a linear combination, one only needs to know the images of the component vectors.

## 3. Preserving linear combinations and span

For a set of vectors `A⊆V`, the span of `A` is the set of all finite linear combinations of the vectors in `A`, denoted `span(A)`.

A linear map satisfies:

\[
\boxed{T(\operatorname{span}(A))
=\operatorname{span}(T(A)).}
\]

where `T(A)={T(a):a∈A}`.

**Proof:** An element of `span(A)` has the form `v=Σᵢcᵢaᵢ`. By preservation of linear combinations:

\[
T(v)=T\left(\sum_i c_ia_i\right)
=\sum_i c_iT(a_i),
\]

so `T(v)∈span(T(A))`. Conversely, every linear combination `ΣᵢcᵢT(aᵢ)` equals `T(Σᵢcᵢaᵢ)`, so it belongs to `T(span(A))`. The two sets are equal.

Corollary: the image of a subspace under a linear map is always a subspace of `W`.

## 4. Image and preimage of subspaces

Let `U` be a subspace of `V` and `T:V→W` be linear.

The **image of U** is:

\[
T(U)=\{T(u):u\in U\}.
\]

The set `T(U)` is a subspace of `W` because:

1. `0_W=T(0_V)` belongs to `T(U)`.
2. If `T(u₁),T(u₂)∈T(U)` and `a,b∈F`, then:

\[
aT(u_1)+bT(u_2)=T(au_1+bu_2)\in T(U),
\]

because `U` is closed under linear combinations.

The **preimage of U** (when `U` is a subspace of `W`) is:

\[
T^{-1}(U)=\{v\in V:T(v)\in U\}.
\]

This preimage is also a subspace of `V`. If `v₁,v₂` belong to the preimage then `T(v₁),T(v₂)∈U`; since `U` is a subspace:

\[
T(av_1+bv_2)=aT(v_1)+bT(v_2)\in U.
\]

Therefore `av₁+bv₂` also belongs to the preimage.

Note: the image `T(U)` and the preimage `T⁻¹(U)` are two different set constructions. The preimage notation can be used even when `T` has no inverse function.

## 5. Kernel: vectors sent to zero

The **kernel** of a linear map `T:V→W` is:

\[
\boxed{\ker(T)=\{v\in V:T(v)=0_W\}.}
\]

The kernel consists of all input vectors mapped to the zero vector. It measures the directions or information components lost by the transformation.

The kernel is always a subspace of `V`:

- `T(0)=0`, so `0∈ker(T)`.
- If `u,v∈ker(T)`, then `T(u)=T(v)=0`.
- For all `a,b∈F`:

\[
T(au+bv)=aT(u)+bT(v)=0,
\]

so `au+bv∈ker(T)`.

### Example: projection onto the horizontal axis

Given:

\[
T:R^2\to R^2,\qquad T(x,y)=(x,0).
\]

We have `T(x,y)=(0,0)` if and only if `x=0`. Therefore:

\[
\ker(T)=\{(0,y):y\in R\}
=\operatorname{span}\{(0,1)\}.
\]

The entire vertical-axis component is discarded.

## 6. Image: reachable vectors

The **image** (actual range) of `T` is:

\[
\boxed{\operatorname{im}(T)=T(V)
=\{T(v):v\in V\}.}
\]

The image consists of every vector in `W` that can be obtained from an input. It is always a subspace of `W`.

For example with the projection:

\[
T(x,y)=(x,0),
\]

we have:

\[
\operatorname{im}(T)=\{(x,0):x\in R\}
=\operatorname{span}\{(1,0)\}.
\]

It is impossible to produce a vector with a nonzero vertical component from this projection.

## 7. Injectivity and the kernel

A map `T:V→W` is **injective** if:

\[
T(u)=T(v)\Rightarrow u=v.
\]

For linear maps, injectivity has a very convenient criterion:

\[
\boxed{T\text{ is injective}\iff\ker(T)=\{0_V\}.}
\]

**Forward proof:** Suppose `T` is injective. Since `T(0)=0`, if `v∈ker(T)` then `T(v)=0=T(0)`. Injectivity gives `v=0`. Thus the kernel contains only the zero vector.

**Converse proof:** Suppose `ker(T)={0}` and `T(u)=T(v)`. Then:

\[
T(u-v)=T(u)-T(v)=0.
\]

It follows that `u-v∈ker(T)`, so `u-v=0`, i.e., `u=v`. Thus `T` is injective.

This condition shows that a linear map is injective when no nonzero vector is lost.

## 8. Surjectivity and isomorphism

A map `T:V→W` is **surjective** if:

\[
\operatorname{im}(T)=W.
\]

In other words, every vector of `W` has at least one preimage in `V`.

A map that is both injective and surjective is called **bijective**. A bijective linear map has an inverse function, and that inverse function is also linear.

If there exists a bijective linear map `T:V→W`, the two vector spaces are called **isomorphic**. They have the same linear structure, even though vectors may be represented using different coordinates.

In finite-dimensional spaces, two spaces over the same field are isomorphic if and only if they have the same dimension.

## 9. Combined example of kernel and image

Consider the map:

\[
T:R^2\to R^2,\qquad T(x,y)=(x+y,2x+2y).
\]

We have:

\[
T(x,y)=(x+y)(1,2).
\]

### Finding the kernel

Solve `T(x,y)=(0,0)`:

\[
\begin{cases}
x+y=0,\\
2x+2y=0.
\end{cases}
\]

The two equations are equivalent, so `y=-x`. Therefore:

\[
\boxed{\ker(T)=\operatorname{span}\{(1,-1)\}.}
\]

The kernel has dimension 1, so `T` is not injective.

### Finding the image

Every output is a multiple of `(1,2)`, and every multiple `c(1,2)` is achieved by choosing `(x,y)=(c,0)`. Therefore:

\[
\boxed{\operatorname{im}(T)=\operatorname{span}\{(1,2)\}.}
\]

The image has dimension 1, so `T` is not surjective onto `R²`.

This example shows that a linear map can be neither injective nor surjective.

## 10. Representing linear maps by matrices

In standard coordinate spaces, every linear map `T:Rⁿ→Rᵐ` can be represented by a matrix `A` of size `m×n`:

\[
\boxed{T(x)=Ax.}
\]

The columns of `A` are the images of the standard basis vectors:

\[
e_1=(1,0,\ldots,0),\quad\ldots,\quad
e_n=(0,\ldots,0,1).
\]

Specifically:

\[
A=\begin{bmatrix}T(e_1)&T(e_2)&\cdots&T(e_n)\end{bmatrix}.
\]

Since every vector `x=(x₁,...,xₙ)` has the representation `x=Σᵢxᵢeᵢ`, preservation of linear combinations gives:

\[
T(x)=\sum_i x_iT(e_i)=Ax.
\]

### Example

With:

\[
T(x,y)=(2x+y,x-3y),
\]

the representing matrix is:

\[
A=\begin{bmatrix}2&1\\1&-3\end{bmatrix},
\qquad
T\begin{pmatrix}x\\y\end{pmatrix}
=A\begin{pmatrix}x\\y\end{pmatrix}.
\]

Knowing only the two columns `T(e₁)` and `T(e₂)` determines the entire map.

## 11. Kernel and image via matrices

With `T(x)=Ax`:

- The kernel is the solution space of the homogeneous system `Ax=0`.
- The image is the space spanned by the columns of `A`, also called the **column space**.

\[
\ker(T)=\{x:Ax=0\},
\qquad
\operatorname{im}(T)=\operatorname{Col}(A).
\]

Therefore, Gaussian elimination techniques help find the kernel, matrix rank, and check whether a vector belongs to the image.

For the example `A=[[1,1],[2,2]]`, the system `Ax=0` gives `x+y=0`, so the kernel is `span{(1,-1)}`. The column space is `span{(1,2)}`.

## 12. Rank–nullity theorem

If `V` is finite-dimensional and `T:V→W` is linear, then:

\[
\boxed{\dim(V)=\dim(\ker T)+\dim(\operatorname{im}T).}
\]

This is the **rank–nullity theorem**. In the matrix representation `A` with `n` columns:

\[
\boxed{n=\operatorname{rank}(A)+\operatorname{nullity}(A).}
\]

where:

- `rank(A)=dim(im(T))` is the rank, the dimension of the column space.
- `nullity(A)=dim(ker(T))` is the dimension of the kernel.

The theorem states that the input dimension is split into two parts: the dimension remaining in the output and the dimension annihilated by the map.

### Corollary in finite-dimensional spaces

If `dim(V)=dim(W)<∞`, then the following statements are equivalent:

- `T` is injective.
- `T` is surjective.
- `T` is bijective.
- `ker(T)={0}`.
- `rank(T)=dim(V)`.

This equivalence depends on the condition that the two spaces have the same finite dimension. In infinite-dimensional spaces, this conclusion cannot be applied mechanically.

## 13. Preserving linear independence

A linear map **does not necessarily preserve the linear independence** of every set of vectors.

If `v₁,...,vₖ` are linearly independent, the images `T(v₁),...,T(vₖ)` may become dependent because some directions are sent into the kernel.

For example, the projection:

\[
T(x,y)=(x,0)
\]

sends the two independent vectors `(1,0)` and `(0,1)` to `(1,0)` and `(0,0)`, which is a dependent set.

However, if `T` is injective, the image of every linearly independent set remains linearly independent.

**Proof:** Suppose:

\[
\sum_{i=1}^{k}a_iT(v_i)=0.
\]

By linearity:

\[
T\left(\sum_{i=1}^{k}a_iv_i\right)=0.
\]

Injectivity is equivalent to the kernel containing only the zero vector, so:

\[
\sum_{i=1}^{k}a_iv_i=0.
\]

Because the `vᵢ` are independent, all `aᵢ=0`. Hence the images are independent.

## 14. Image of a basis and dimension

If `B={v₁,...,vₙ}` is a basis of `V`, then:

\[
\operatorname{im}(T)
=\operatorname{span}\{T(v_1),\ldots,T(v_n)\}.
\]

The images of the basis vectors span the image, though they are not necessarily independent. Only when `T` is injective is the image set of a basis independent.

If `T` is an isomorphism, the image of a basis of `V` is a basis of `W`. Then:

\[
\dim(V)=\dim(W).
\]

Thus, a linear map can reduce dimension when it is not injective, whereas an isomorphism preserves dimension and the entire linear structure.

## 15. Composition of linear maps

Given two linear maps:

\[
T:U\to V,\qquad S:V\to W.
\]

The composition:

\[
S\circ T:U\to W
\]

is also linear. Indeed:

\[
\begin{aligned}
(S\circ T)(au+bv)
&=S(T(au+bv))\\
&=S(aT(u)+bT(v))\\
&=aS(T(u))+bS(T(v)).
\end{aligned}
\]

If `T` has matrix `A` and `S` has matrix `B`, then the composition has matrix:

\[
\boxed{BA.}
\]

Order matters: `A` is applied first and then `B`, so the matrices are multiplied from right to left.

## 16. Inverse maps and invertible matrices

If `T:V→W` is bijective, there exists an inverse function:

\[
T^{-1}:W\to V.
\]

The inverse function of a bijective linear map is also linear. If `T(x)=Ax` with `A` a square matrix, the following conditions are equivalent:

- `A` is invertible.
- `det(A)≠0`.
- `rank(A)=n`.
- `ker(T)={0}`.
- `T` is bijective.

Then:

\[
T^{-1}(y)=A^{-1}y.
\]

If `A` is not square, the concepts of determinant and two-sided inverse do not apply directly; injectivity, surjectivity, or left/right inverses must be examined separately.

## 17. What linear maps do not automatically preserve

The two linearity axioms preserve linear combinations, yet do not require preserving length, angle, distance, or inner products.

### Length is not necessarily preserved

With `T(x)=2x`, all lengths are multiplied by 2:

\[
\|T(x)\|=2\|x\|.
\]

This is a linear map but not an isometry.

### Angles are not necessarily preserved

Different scaling along different axes, such as `T(x,y)=(2x,y)`, can change the angle between two vectors.

### Inner products are not necessarily preserved

In general:

\[
\langle T(u),T(v)\rangle
\ne\langle u,v\rangle.
\]

Only maps satisfying an additional condition preserve inner products.

## 18. Orthogonal matrices and length preservation

In `Rⁿ` with the standard Euclidean inner product, a square matrix `Q` is called **orthogonal** if:

\[
\boxed{Q^TQ=I.}
\]

The map `T(x)=Qx` preserves the inner product:

\[
\begin{aligned}
\langle Q u,Q v\rangle
&=(Qu)^T(Qv)\\
&=u^TQ^TQv\\
&=u^Tv\\
&=\langle u,v\rangle.
\end{aligned}
\]

Therefore it also preserves length:

\[
\boxed{\|Qx\|=\|x\|.}
\]

And preserves distance:

\[
\|Qu-Qv\|=\|Q(u-v)\|=\|u-v\|.
\]

Rotations and reflections across the origin are typical examples of orthogonal transformations. An orthogonal matrix has columns forming an orthonormal basis.

### Example: rotation in the plane

The rotation matrix by angle `θ` is:

\[
Q=\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}.
\]

We have `QᵀQ=I`, so rotation preserves length, angle, inner product, and distance. At the same time `det(Q)=1`, so it preserves orientation.

## 19. Angle preservation and similarity transformations

If `Q` is orthogonal and `c` is a constant, the map:

\[
T(x)=cQx
\]

satisfies:

\[
\|T(x)\|=|c|\|x\|.
\]

For `c≠0`, all lengths are scaled by the same factor and all angles are preserved. This is a linear similarity transformation: combining rotation or reflection with uniform scaling.

However, if `|c|≠1`, lengths and distances are not preserved absolutely; they are only multiplied by the same factor. The inner product is multiplied by `c²`:

\[
\langle T(u),T(v)\rangle
=c^2\langle u,v\rangle.
\]

## 20. Determinant and volume

For a linear map `T:Rⁿ→Rⁿ` with square matrix `A`, the absolute value of the determinant gives the volume scaling factor:

\[
\boxed{\operatorname{Vol}(A(S))
=|\det(A)|\operatorname{Vol}(S)}
\]

for suitable measurable regions `S`.

- `|det(A)|>1`: volume is magnified.
- `0<|det(A)|<1`: volume is shrunk.
- `det(A)=0`: space is flattened to a lower dimension and the `n`-dimensional volume of the image is 0.
- `|det(A)|=1`: volume is preserved.

The sign of the determinant indicates orientation:

- `det(A)>0`: preserves orientation.
- `det(A)<0`: reverses orientation.

An orthogonal matrix always has `det(Q)=±1`, so it preserves volume. However, preserving volume is not enough to preserve length or angle: shrinking along one axis and stretching along another can have determinant 1 while still distorting shapes.

## 21. Preserving structure in applications

### Computer graphics

Position vectors, directions, and geometric transformations are commonly represented by matrices. Orthogonal rotations and reflections preserve distances; scaling changes sizes; projections can lose one or more dimensions.

### Machine learning and dimensionality reduction

A linear transformation moves data from one feature space to another. The kernel describes the discarded directions; the image describes the reachable outputs. Projection onto a subspace retains certain components and discards the remaining orthogonal part.

### Signal processing

Linear filters preserve sums and scalar multiples of signals under the linear model. Orthogonal transformations such as certain normalized forms of the discrete Fourier transform preserve energy under the Euclidean norm.

### Changing coordinate systems

An invertible linear map converts representations between basis systems. The geometric vector remains the same object; only its coordinates change. The change-of-basis matrix is invertible because both bases represent the same space.

## 22. Testing linearity with examples and counterexamples

To determine whether a function is linear, check the two conditions for all vectors and all scalars. A single counterexample is enough to prove a function is not linear.

### Linear example

\[
T(x,y,z)=(x+2y,3z).
\]

Each output component is a linear combination of the input components, with no added constants or products between variables. Hence `T` is linear.

### Non-linear squaring map

\[
S:R\to R,\qquad S(x)=x^2.
\]

Choose `u=v=1`:

\[
S(u+v)=S(2)=4,
\]

whereas:

\[
S(u)+S(v)=1+1=2.
\]

Additivity is violated, so `S` is not linear.

### Non-linear function with an added constant

\[
S(x)=3x+2.
\]

We have `S(0)=2≠0`, so it is not linear. If the constant is removed, `T(x)=3x` is linear.

### Non-linear product of two coordinates

\[
S(x,y)=xy.
\]

This function does not preserve addition in general because `(x₁+x₂)(y₁+y₂)` contains cross terms. Hence it is not a linear map from `R²` to `R`.

## 23. Python code illustrating matrix transformations

For a matrix `A`, the multiplication `A @ x` always defines a linear map on vectors of compatible dimension.

```python
import numpy as np

A = np.array([
    [2.0, 1.0],
    [1.0, -3.0],
])

def transform(x):
    return A @ x

u = np.array([1.0, 2.0])
v = np.array([-1.0, 3.0])
a, b = 2.5, -0.5

left = transform(a * u + b * v)
right = a * transform(u) + b * transform(v)
assert np.allclose(left, right)

print("rank:", np.linalg.matrix_rank(A))
print("determinant:", np.linalg.det(A))
```

The `allclose` check confirms preservation of linear combinations within machine floating-point error. For this specific matrix, the determinant is nonzero, so the map is bijective on `R²`.

### Checking that rotation preserves length

```python
import numpy as np

theta = np.pi / 3
Q = np.array([
    [np.cos(theta), -np.sin(theta)],
    [np.sin(theta),  np.cos(theta)],
])

x = np.array([3.0, 4.0])
assert np.allclose(Q.T @ Q, np.eye(2))
assert np.isclose(np.linalg.norm(Q @ x), np.linalg.norm(x))
```

Rotation preserves the Euclidean norm because `QᵀQ=I`. Numerical checks only illustrate; algebraic proofs establish the property for all vectors.

## 24. Common mistakes

**Checking only `T(u+v)=T(u)+T(v)` while forgetting scalar multiplication.** Both axioms must be checked, or the combined form must be verified for all `a,b,u,v`.

**Assuming every geometric transformation is linear.** Translation by a nonzero shift vector is affine, not linear, because it does not fix the origin.

**Assuming linearity means length preservation.** Scaling `T(x)=2x` is linear yet multiplies lengths by 2.

**Confusing image with the entire codomain.** The image consists only of the outputs actually achieved; a map is surjective only when the image equals the codomain.

**Confusing the kernel with the output set.** The kernel lies in the domain `V`; the image lies in the codomain `W`.

**Assuming linear independence is always preserved.** A non-injective map can send nonzero vectors to 0 and make the image set dependent.

**Using the rank–nullity theorem without checking finite dimension.** The dimension formula in this form requires a finite-dimensional domain.

**Confusing volume preservation with distance preservation.** `|det(A)|=1` only preserves volume; it does not guarantee `AᵀA=I`.

**Forgetting the absolute value in the volume factor.** Volume is multiplied by `|det(A)|`, while the sign of the determinant indicates orientation.

**Multiplying composition matrices in the wrong order.** If `T` has matrix `A` and then `S` has matrix `B`, the composition `S∘T` has matrix `BA`.

## 25. Procedure for analyzing a linear map

1. **Identify domain and codomain:** clearly state `T:V→W` and the scalar field.
2. **Check linearity:** verify addition and scalar multiplication or the linear combination formula.
3. **Find images of a basis:** determine the representing matrix with respect to the chosen basis.
4. **Find the kernel:** solve `T(v)=0` or `Ax=0`.
5. **Find the image:** take the span of the basis images or the column space of the matrix.
6. **Check injectivity:** the kernel contains only the zero vector.
7. **Check surjectivity:** the image equals the codomain.
8. **Use rank–nullity:** verify that kernel dimension plus image dimension equals domain dimension.
9. **Examine geometric properties:** if length/inner product preservation is needed, check `AᵀA=I`; if volume preservation is needed, check `|det(A)|=1` for a square matrix.
10. **Interpret lost or retained information:** the kernel indicates annihilated directions; the image indicates the reachable output space.

## 26. Self-check

1. State the two conditions defining a linear map.
2. Why must every linear map send the zero vector to the zero vector?
3. Is the map `T(x,y)=(x+y,2x+2y)` linear?
4. Find the kernel of `T(x,y)=(x,0)`.
5. Find the image of the projection `T(x,y)=(x,0)` in `R²`.
6. State the kernel condition for a linear map to be injective.
7. Distinguish image and codomain.
8. If `dim(V)=7` and `dim(ker T)=2`, compute `dim(im T)`.
9. Does an injective linear map preserve linear independence?
10. Which matrix represents `T(x,y)=(2x+y,x-3y)`?
11. What condition on a square matrix `Q` ensures a transformation preserves the Euclidean inner product?
12. What property does `|det(A)|=1` guarantee? Does it guarantee distance preservation?
13. If `T` has matrix `A` and `S` has matrix `B`, what is the matrix of `S∘T`?
14. Why is the translation `S(x)=x+c` with `c≠0` not linear?

**Answer hints:**

1. `T(u+v)=T(u)+T(v)` and `T(av)=aT(v)` for all vectors and scalars.
2. Because `T(0)=T(0+0)=T(0)+T(0)`, which yields `T(0)=0`.
3. Yes. Each component is a linear combination of `x,y`.
4. `ker(T)={(0,y):y∈R}=span{(0,1)}`.
5. `im(T)={(x,0):x∈R}=span{(1,0)}`.
6. `T` is injective if and only if `ker(T)={0}`.
7. The codomain is the declared target set; the image is the set of outputs actually achieved and is a subset of the codomain.
8. By rank–nullity, `dim(im T)=7-2=5`.
9. Yes. If a linear combination of the images equals 0, linearity and injectivity imply the linear combination of inputs equals 0; independence of the inputs forces all coefficients to be 0.
10. `A=[[2,1],[1,-3]]`.
11. `QᵀQ=I`.
12. It preserves volume; it does not necessarily preserve distance. `AᵀA=I` is required to preserve inner products and Euclidean distances.
13. `BA`.
14. Because `S(0)=c≠0`, violating the mandatory property `T(0)=0` of a linear map.

## Conclusion

Linear maps preserve vector addition and scalar multiplication, and therefore preserve all linear combinations, the zero vector, and subspace structure. The kernel describes the annihilated directions; the image describes the reachable outputs. Injectivity is equivalent to the kernel containing only the zero vector, while surjectivity is equivalent to the image equaling the codomain. In finite-dimensional spaces, the rank–nullity theorem relates the domain dimension to the kernel and image. Matrices represent maps with respect to bases; composition corresponds to matrix multiplication in the proper order. Geometric properties such as length and inner product preservation require the orthogonality condition `QᵀQ=I`, while volume preservation requires only `|det(A)|=1` for square matrices. Clearly distinguishing properties that always hold for linear maps from those requiring additional conditions enables accurate analysis of transformations in linear algebra and computer science applications.

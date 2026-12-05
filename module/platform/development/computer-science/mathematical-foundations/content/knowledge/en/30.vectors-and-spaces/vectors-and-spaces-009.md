# Kernel, image, and the rank-nullity theorem

A linear transformation may map multiple input vectors to the same output. Those vectors that are mapped to the zero vector form the **kernel** of the transformation. The set of all outputs that can be produced forms the **image**. These two subspaces describe what the transformation discards and what it can represent.

The rank–nullity theorem relates the sizes of the kernel and the image to the dimension of the input space. If the domain is finite-dimensional, then:

\[
\boxed{\dim V=\dim\ker T+\dim\operatorname{im}T.}
\]

The dimension of the image is called the **rank**; the dimension of the kernel is called the **nullity**. This theorem is a core tool for analyzing systems of linear equations, checking injectivity/surjectivity, determining the number of degrees of freedom, and understanding the information lost through a transformation.

This lesson belongs to the **Vectors and Vector Spaces** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. We will define the kernel and image, prove they are subspaces, state and prove the rank–nullity theorem, and then apply it to matrices and systems of linear equations.

After this lesson, you will be able to:

- Determine the kernel and image of a linear transformation.
- Prove that the kernel is a subspace of the domain and the image is a subspace of the codomain.
- Compute rank and nullity from a matrix.
- State and prove the rank–nullity theorem in the finite-dimensional case.
- Use the theorem to check injectivity and surjectivity.
- Describe the solution set of a linear system as a particular solution plus the kernel.
- Identify the number of degrees of freedom and the directions annihilated by the transformation.

## 1. Context: linear transformations

Let V and W be two vector spaces over the same field, usually `ℝ` or `ℂ`. A map:

\[
T:V\to W
\]

is a **linear transformation** if for all `u,v∈V` and all scalars `a,b`:

\[
T(au+bv)=aT(u)+bT(v).
\]

This condition ensures that the transformation preserves vector addition and scalar multiplication. In particular:

\[
T(0_V)=0_W.
\]

The kernel and image are defined for linear transformations. Linearity is the condition that gives these two sets subspace structure and allows applying the rank–nullity theorem.

## 2. Kernel of a transformation

The **kernel** of T is the set of all vectors in V mapped to the zero vector of W:

\[
\boxed{\ker T=\{v\in V:T(v)=0_W\}.}
\]

A vector lying in the kernel is a direction that the transformation cannot distinguish from the zero vector after mapping. If `v∈ker T`, then:

\[
T(v)=0_W.
\]

### Simple example

Consider the projection:

\[
T:\mathbb R^3\to\mathbb R^2,
\qquad T(x,y,z)=(x,y).
\]

We have `T(x,y,z)=(0,0)` if and only if `x=0` and `y=0`; z can be arbitrary. Therefore:

\[
\ker T=\{(0,0,z):z\in\mathbb R\}
=\operatorname{span}\{(0,0,1)\}.
\]

The kernel is the z-axis. The projection removes the z-component, so any vectors differing only in the z-component have the same image.

### The kernel is a subspace

We prove `ker T` is a subspace of V.

1. **Contains the zero vector:** since T is linear, `T(0_V)=0_W`; hence `0_V∈ker T`.
2. **Closed under linear combinations:** if `u,v∈ker T` and a,b are scalars, then:

\[
T(au+bv)=aT(u)+bT(v)=a0_W+b0_W=0_W.
\]

Thus `au+bv∈ker T`.

It follows that:

\[
\boxed{\ker T\text{ is a subspace of }V.}
\]

Because it is a subspace, the kernel has a basis and a dimension. That dimension is precisely the nullity of T.

## 3. Image of a transformation

The **image** of T is the set of all vectors in W that can be obtained from an input belonging to V:

\[
\boxed{\operatorname{im}T=\{T(v):v\in V\}.}
\]

The image is always a subset of W, though it can be smaller than W. If every vector in W is the image of at least one vector in V, T is surjective and `im T=W`.

### Projection example

With the projection `T(x,y,z)=(x,y)` above, every pair `(a,b)∈ℝ²` is the image of `(a,b,0)`. Therefore:

\[
\operatorname{im}T=\mathbb R^2.
\]

### The image is a subspace

We prove `im T` is a subspace of W.

1. **Contains the zero vector:** `0_W=T(0_V)`, so `0_W∈im T`.
2. **Closed under linear combinations:** if `y₁,y₂∈im T`, there exist `v₁,v₂∈V` such that `y₁=T(v₁)` and `y₂=T(v₂)`. For all scalars a,b:

\[
\begin{aligned}
ay_1+by_2
&=aT(v_1)+bT(v_2)\\
&=T(av_1+bv_2).
\end{aligned}
\]

Since `av₁+bv₂∈V`, we have `ay₁+by₂∈im T`.

Therefore:

\[
\boxed{\operatorname{im}T\text{ is a subspace of }W.}
\]

## 4. Rank and nullity

If V is finite-dimensional, we define:

\[
\boxed{\operatorname{nullity}(T)=\dim(\ker T)}
\]

and:

\[
\boxed{\operatorname{rank}(T)=\dim(\operatorname{im}T).}
\]

- **Nullity** counts the number of independent directions in the domain mapped to the zero vector.
- **Rank** counts the number of independent directions that the transformation can produce in the image.

If `dim V=n` and `dim W=m`, then:

\[
0\le\operatorname{nullity}(T)\le n,
\]

\[
0\le\operatorname{rank}(T)\le\min(n,m).
\]

The rank cannot exceed the dimension of either the domain or the codomain, because the image is produced from V and simultaneously is a subspace of W.

## 5. Rank–nullity theorem

**Rank–nullity theorem:** Let T be a linear transformation from a finite-dimensional vector space V to a vector space W. Then:

\[
\boxed{
\dim V=\operatorname{rank}(T)+\operatorname{nullity}(T).
}
\]

If `dim V=n`, rank is r, and nullity is k, then:

\[
n=r+k.
\]

The theorem states that all dimensions of the domain are split into two parts: the dimensions remaining in the image and the dimensions annihilated in the kernel.

### Proof

Suppose `dim V=n` and choose a basis of the kernel:

\[
\{k_1,k_2,\ldots,k_s\}
\]

with `s=dim(ker T)`. Extend this basis to a basis of V:

\[
\{k_1,\ldots,k_s,u_1,\ldots,u_r\}.
\]

Because this is a basis of V, we have:

\[
n=s+r.
\]

We will prove that the vectors:

\[
\{T(u_1),T(u_2),\ldots,T(u_r)\}
\]

form a basis of `im T`.

**Step 1 – They span the image.** For every `y∈im T`, there exists `v∈V` such that `y=T(v)`. Since `k₁,...,kₛ,u₁,...,uᵣ` is a basis, we can write:

\[
v=\sum_{j=1}^{s}a_jk_j+\sum_{i=1}^{r}b_iu_i.
\]

Applying T:

\[
\begin{aligned}
y=T(v)
&=\sum_{j=1}^{s}a_jT(k_j)
 +\sum_{i=1}^{r}b_iT(u_i)\\
&=\sum_{i=1}^{r}b_iT(u_i),
\end{aligned}
\]

because every `kⱼ` belongs to the kernel so `T(kⱼ)=0_W`. Thus the `T(uᵢ)` span the entire image.

**Step 2 – They are linearly independent.** Suppose:

\[
\sum_{i=1}^{r}c_iT(u_i)=0_W.
\]

By linearity:

\[
T\left(\sum_{i=1}^{r}c_iu_i\right)=0_W.
\]

Hence `Σcᵢuᵢ∈ker T`. Every vector in the kernel is a linear combination of the basis `k₁,...,kₛ`, so there exist coefficients dⱼ such that:

\[
\sum_{i=1}^{r}c_iu_i=\sum_{j=1}^{s}d_jk_j.
\]

Moving all terms to one side:

\[
\sum_{i=1}^{r}c_iu_i-\sum_{j=1}^{s}d_jk_j=0_V.
\]

Since `k₁,...,kₛ,u₁,...,uᵣ` are linearly independent, all coefficients must equal 0. In particular, `cᵢ=0` for all i. Thus the `T(uᵢ)` are linearly independent.

The two steps show that the `T(uᵢ)` form a basis of the image. Therefore:

\[
\dim(\operatorname{im}T)=r.
\]

Combining with `dim(ker T)=s` and `n=s+r`, we obtain:

\[
\boxed{\dim V=\dim(\ker T)+\dim(\operatorname{im}T).}
\]

The theorem is proved.

## 6. Matrix interpretation

Every `m×n` matrix `A` defines a linear transformation:

\[
T_A:\mathbb R^n\to\mathbb R^m,
\qquad T_A(x)=Ax.
\]

In this representation:

- The kernel is the solution space of the homogeneous system `Ax=0`.
- The image is the column space of A, i.e., the space spanned by the columns of A.
- Rank is the dimension of the column space, equal to the number of pivots in echelon form.
- Nullity is the dimension of the solution space of `Ax=0`.

The rank–nullity theorem becomes:

\[
\boxed{\operatorname{rank}(A)+\operatorname{nullity}(A)=n,}
\]

where n is the **number of columns** of A, which is also the number of variables in the system `Ax=0`.

If Gaussian elimination reduces A to an echelon form with r pivots, then there are r basic variables and `n−r` free variables. Each free variable corresponds to an independent parameter in the solution of the homogeneous system, so:

\[
\operatorname{nullity}(A)=n-r.
\]

### Note on the basis of the column space

Row reduction identifies the positions of the pivot columns and computes the rank. When writing a basis for the column space of the **original matrix**, we take the corresponding pivot columns from the original A, not the columns of the row-reduced matrix. Row operations preserve rank but in general change the column vectors themselves.

## 7. Complete example: computing kernel, image, rank, and nullity

Consider the matrix:

\[
A=\begin{bmatrix}
1&2&1\\
0&1&1
\end{bmatrix}
\]

and the transformation `T_A:ℝ³→ℝ²`:

\[
T_A(x,y,z)=(x+2y+z,\ y+z).
\]

### Finding the kernel

Solve the system `Ax=0`:

\[
\begin{cases}
x+2y+z=0,\\
y+z=0.
\end{cases}
\]

From the second equation, `y=−z`. Substituting into the first equation:

\[
x+2(-z)+z=0\Rightarrow x=z.
\]

Setting `z=t`, we get:

\[
(x,y,z)=t(1,-1,1).
\]

Thus:

\[
\boxed{\ker T_A=\operatorname{span}\{(1,-1,1)\}.}
\]

A basis of the kernel has one vector, so:

\[
\boxed{\operatorname{nullity}(A)=1.}
\]

### Finding the image

The columns of A are:

\[
c_1=\begin{bmatrix}1\\0\end{bmatrix},\quad
c_2=\begin{bmatrix}2\\1\end{bmatrix},\quad
c_3=\begin{bmatrix}1\\1\end{bmatrix}.
\]

We notice that:

\[
c_3=-c_1+c_2.
\]

The two vectors `c₁,c₂` are linearly independent and span `ℝ²`. Therefore:

\[
\boxed{\operatorname{im}T_A=\mathbb R^2,\qquad
\operatorname{rank}(A)=2.}
\]

### Verifying the theorem

The domain has dimension 3. We have:

\[
\operatorname{rank}(A)+\operatorname{nullity}(A)
=2+1=3.
\]

The result matches the rank–nullity theorem.

| Quantity | Result |
|---|---|
| Domain dimension | 3 |
| Kernel | `span{(1,−1,1)}` |
| Nullity | 1 |
| Image | `ℝ²` |
| Rank | 2 |
| Rank + nullity | 3 |

## 8. Consequences for injectivity

A map T is **injective** if:

\[
T(u)=T(v)\Rightarrow u=v.
\]

For a linear transformation, T is injective if and only if the kernel contains only the zero vector:

\[
\boxed{T\text{ is injective}\iff\ker T=\{0_V\}.}
\]

### Forward and converse proofs

If T is injective and `v∈ker T`, then:

\[
T(v)=0_W=T(0_V).
\]

By injectivity, `v=0_V`. Since the kernel always contains the zero vector, it follows that `ker T={0_V}`.

Conversely, suppose `ker T={0_V}` and `T(u)=T(v)`. Then:

\[
T(u-v)=T(u)-T(v)=0_W.
\]

Thus `u−v∈ker T`, so `u−v=0_V` and `u=v`. Hence T is injective.

### Using rank–nullity

If `dim V=n` is finite, we have:

\[
\begin{aligned}
T\text{ is injective}
&\iff\operatorname{nullity}(T)=0\\
&\iff\operatorname{rank}(T)=n.
\end{aligned}
\]

For a matrix A with n columns, T_A is injective if and only if A has a pivot in every column.

## 9. Consequences for surjectivity

T is **surjective** if every `w∈W` has at least one `v∈V` such that `T(v)=w`. By definition:

\[
\boxed{T\text{ is surjective}\iff\operatorname{im}T=W.}
\]

If `dim W=m`, this is equivalent to:

\[
\boxed{T\text{ is surjective}\iff\operatorname{rank}(T)=m.}
\]

For an `m×n` matrix, T_A is surjective onto `ℝᵐ` when A has a pivot in every row, i.e., rank equals m.

In the example from the previous section, rank equals 2 and the codomain is `ℝ²`, so T_A is surjective. However, the kernel has dimension 1, so T_A is not injective.

## 10. Case where domain and codomain have the same dimension

Suppose V and W are finite-dimensional and:

\[
\dim V=\dim W=n.
\]

Then the following conditions are equivalent:

- T is injective.
- T is surjective.
- T is invertible (is a linear isomorphism).
- `ker T={0}`.
- `rank(T)=n`.

The reason is that by rank–nullity, if the kernel is zero then the rank equals n. Since the codomain also has dimension n, the image has dimension n and therefore equals all of W. The converse follows similarly.

For an n×n square matrix, this is equivalent to the matrix being invertible and having a nonzero determinant.

## 11. Systems of linear equations and solution set structure

Consider the system:

\[
Ax=b.
\]

The system has a solution if and only if:

\[
b\in\operatorname{im}T_A,
\]

meaning b lies in the column space of A.

If `x₀` is a particular solution, then every solution x satisfies:

\[
A x=b=A x_0.
\]

It follows that:

\[
A(x-x_0)=0,
\]

so `x−x₀∈ker A`. Therefore the solution set is:

\[
\boxed{x=x_0+z,\qquad z\in\ker A.}
\]

If the system has a solution, the solution set is an affine space whose dimension equals the nullity of A.

- Nullity equals 0: the solution is unique.
- Nullity greater than 0: there are infinitely many solutions if the field is `ℝ` or `ℂ`.
- The system has no solution: b lies outside the image of A.

### Continuing example

With the matrix A in section 7, consider:

\[
b=\begin{bmatrix}3\\1\end{bmatrix}.
\]

We see that `x₀=(1,1,0)` is a solution because:

\[
A\begin{bmatrix}1\\1\\0\end{bmatrix}
=\begin{bmatrix}3\\1\end{bmatrix}.
\]

The kernel of A is `span{(1,−1,1)}`, so every solution has the form:

\[
\boxed{
\begin{bmatrix}x\\y\\z\end{bmatrix}
=\begin{bmatrix}1\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\-1\\1\end{bmatrix},
\quad t\in\mathbb R.
}
\]

Equivalently:

\[
x=1+t,\qquad y=1-t,\qquad z=t.
\]

One free parameter appears because the nullity equals 1.

## 12. Geometric meaning and applications in computer science

### Kernel as lost directions

If `v∈ker T`, then:

\[
T(u+v)=T(u)+T(v)=T(u).
\]

Therefore two inputs u and `u+v` cannot be distinguished through the output of T. The kernel describes the input differences that the transformation erases.

### Image as representable outputs

The image indicates which output vectors can be produced. If the image is smaller than W, there are output targets in W that cannot be reached by any input.

### Compression and dimensionality reduction

A linear transformation from `ℝⁿ` to `ℝᵐ` with rank r produces only r independent output directions. If the nullity is positive, there are input data directions that are annihilated. This can be intentional in projection or dimensionality reduction, or it can discard necessary information.

### Constraint systems and optimization

In solving `Ax=b`, rank indicates the number of independent linear constraints; nullity indicates the number of remaining degrees of freedom when the system is consistent. This is important information in solving systems, linear optimization, and analyzing dependent constraints.

### Identifiability testing

If two distinct input configurations yield the same output, their difference lies in the kernel. A model can uniquely identify the input from the output only when the kernel is zero on the domain under consideration.

## 13. Common mistakes

- **Confusing kernel with image:** the kernel lies in the domain V; the image lies in the codomain W.
- **Forgetting the zero-vector condition:** the kernel is the set of v satisfying `T(v)=0_W`, not the set of v with `T(v)=v`.
- **Assuming the image always equals the codomain:** the image equals W only when T is surjective.
- **Assuming every map has a subspace as its kernel:** this conclusion relies on linearity.
- **Using codomain dimension in the rank–nullity formula:** the formula uses `dim V`, the domain dimension.
- **Confusing rank with the number of rows or columns:** rank is the image dimension, equal to the number of pivots; it does not necessarily equal m or n.
- **Confusing nullity with the number of variables:** nullity is the dimension of the solution space of `Ax=0`, equal to the number of free variables after Gaussian elimination.
- **Taking pivot columns from the row-reduced matrix as a basis of the original column space:** one must take the corresponding columns from the original matrix A.
- **Concluding injectivity solely from nonzero columns:** the columns must be linearly independent; having nonzero columns is not enough.
- **Concluding surjectivity solely from having more columns than rows:** rank must equal the codomain dimension.
- **Relying solely on row and column counts without checking rank:** if `n>m`, a map `ℝⁿ→ℝᵐ` cannot be injective; if `m>n`, it cannot be surjective. In cases where dimensions do not rule out the property, the actual rank must be checked.
- **Applying rank–nullity to nonlinear maps:** the theorem as stated here requires a linear transformation and a finite-dimensional domain.
- **Confusing an inconsistent system with a nonzero kernel:** the kernel considers the homogeneous system `Ax=0`; the system `Ax=b` can have no solution even when the kernel is nontrivial.

## 14. Procedure for solving kernel, image, and rank–nullity problems

Given a linear transformation or matrix, follow these steps:

1. **Identify domain and codomain:** clearly state `T:V→W`, or for an `m×n` matrix A, identify `V=ℝⁿ`, `W=ℝᵐ`.
2. **Find the kernel:** solve `T(v)=0` or `Ax=0`; parameterize the solution and find a basis.
3. **Compute nullity:** count the number of vectors in the kernel basis.
4. **Find the image:** determine the span of the images of a basis of V; for a matrix, examine the column space.
5. **Compute rank:** find the number of independent columns or pivots.
6. **Verify the theorem:** confirm `rank+nullity=dim V`.
7. **Check injectivity:** the kernel contains only the zero vector, equivalently rank equals `dim V`.
8. **Check surjectivity:** the image equals W, equivalently rank equals `dim W`.
9. **Solve the non-homogeneous system if applicable:** check `b∈im A`; if a particular solution x₀ exists, write all solutions as `x₀+ker A`.
10. **Interpret:** state the number of degrees of freedom, the annihilated directions, and the reachable outputs.

| Question | Tool |
|---|---|
| Which inputs map to 0? | Solve `T(v)=0`; find the kernel |
| Which outputs can be produced? | Find the image or column space |
| How many independent output directions are there? | `rank(T)=dim(im T)` |
| How many degrees of freedom are in the kernel? | `nullity(T)=dim(ker T)` |
| Can rank and nullity be verified? | `rank+nullity=dim V` |
| Is T injective? | `ker T={0}` or rank equals `dim V` |
| Is T surjective? | `im T=W` or rank equals `dim W` |
| Does `Ax=b` have a solution? | `b∈im A` |
| If solvable, what are all solutions? | `x=x₀+z`, `z∈ker A` |

## 15. Self-check exercises

**Exercise 1 – Projection.** Given `T:ℝ³→ℝ²`, `T(x,y,z)=(x,y)`. Find the kernel, image, rank, and nullity. Is T injective and surjective?

**Exercise 2 – Sum map.** Given `T:ℝ²→ℝ`, `T(x,y)=x+y`. Find a basis for the kernel and image; compute rank and nullity; verify the theorem.

**Exercise 3 – Matrix.** Given:

\[
A=\begin{bmatrix}1&2&1\\0&1&1\end{bmatrix}.
\]

Solve `Ax=0`, find a kernel basis, determine an image basis, and compute rank/nullity.

**Exercise 4 – Injectivity and surjectivity.** A linear map `T:ℝ⁴→ℝ³` has rank 3. Compute the nullity and determine whether T is injective or surjective.

**Exercise 5 – Dimensions.** Can there exist an injective linear transformation `ℝ³→ℝ²`? Can there exist a surjective linear transformation `ℝ²→ℝ³`? Explain using rank–nullity and rank bounds.

**Exercise 6 – System of equations.** With the matrix in Exercise 3, solve `Ax=(3,1)ᵀ` and express all solutions as a particular solution plus the kernel.

**Exercise 7 – Square matrix.** Let A be a 4×4 matrix with rank 4. State conclusions about kernel, nullity, injectivity, surjectivity, and invertibility.

**Exercise 8 – Statement check.** True or false: “If the image of T equals W then the kernel of T contains only the zero vector.” Give a counterexample or an additional condition making the statement true.

**Exercise 9 – Information meaning.** A linear transformation from `ℝ⁵` to `ℝ³` has rank 2. Compute the nullity and explain how many independent input directions are annihilated and how many independent directions can appear in the output.

**Comprehensive exercise:** A system transforms a feature vector `x∈ℝ⁶` into an output `y=Ax∈ℝ⁴`. The matrix A has rank 3. (a) Compute the nullity; (b) explain the dimensions of the kernel and image; (c) conclude whether T is injective or surjective; (d) describe the set of all inputs producing a known output y if the system is solvable; (e) explain the meaning of the kernel for uniquely recovering the input data.

The kernel describes the inputs annihilated by a linear transformation; the image describes all reachable outputs. Rank is the dimension of the image, while nullity is the dimension of the kernel. The rank–nullity theorem guarantees that the sum of the two quantities equals the dimension of the domain. From this, we can analyze injectivity, surjectivity, degrees of freedom of a linear system, and the amount of information lost in a transformation.

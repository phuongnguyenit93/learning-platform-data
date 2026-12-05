# Bases, basis coordinates, and dimension

In the **Vectors and Vector Spaces** chapter, this lesson presents three tightly connected concepts: the basis of a vector space, coordinates of a vector with respect to a basis, and the dimension of the space. A basis is a set of vectors that both spans the entire space via linear combinations and is linearly independent. Thanks to this property, every vector has a unique representation in the basis; the number of coefficients in the representation is precisely the dimension of the finite-dimensional space. Choosing an appropriate basis converts vector operations into operations on tuples of numbers, matrices, and algorithms.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops skills in reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. In computer science, bases and coordinates appear in data representation, graphics, signal processing, machine learning, solving linear systems, and dimensionality reduction.

After this lesson, learners can:

- Distinguish linear combinations, span, and linear independence.
- Define a basis using the two conditions of spanning and linear independence.
- Explain why representation with respect to a basis is unique.
- Find the coordinates of a vector with respect to a given basis.
- Test whether a set of vectors is a basis using Gaussian elimination or the determinant.
- Determine the dimension from the number of vectors in a basis.
- Relate dimension to matrix rank, subspaces, and the rank–nullity theorem.
- Change coordinates between two bases and interpret the change-of-basis matrix.
- Identify common mistakes when mixing up a vector with its coordinate column.

## 1. Vector spaces and linear combinations

A **vector space** `V` over a number field `F` is a set with vector addition and scalar multiplication, satisfying the vector space axioms. In basic examples, `F` is usually `\mathbb R` or `\mathbb C`.

If `v₁,...,vₖ∈V` and `a₁,...,aₖ∈F`, the expression:

\[
a_1v_1+a_2v_2+\cdots+a_kv_k
\]

is called a **linear combination** of the vectors `v₁,...,vₖ`.

Example in `\mathbb R^2`, with:

\[
v_1=(1,0),\qquad v_2=(0,1),
\]

we have:

\[
(3,-2)=3v_1-2v_2.
\]

The two coefficients `3` and `−2` indicate how to combine the two vectors to produce the target vector.

## 2. Span

The set of all linear combinations of `v₁,...,vₖ` is called their **span**:

\[
\boxed{
\operatorname{span}\{v_1,\ldots,v_k\}
=\left\{\sum_{i=1}^{k}a_iv_i:a_i\in F\right\}.
}
\]

The span is the smallest subspace of `V` containing all the given vectors.

A set of vectors **spans** `V` if:

\[
\operatorname{span}\{v_1,\ldots,v_k\}=V.
\]

This means every vector in `V` can be expressed as a linear combination of the chosen set.

### Example in the plane

The two vectors:

\[
v_1=(1,1),\qquad v_2=(1,-1)
\]

span `\mathbb R^2`. Indeed, for any vector `(x,y)`, we solve:

\[
(x,y)=a(1,1)+b(1,-1).
\]

Comparing coordinates:

\[
a+b=x,\qquad a-b=y.
\]

The system has the solution:

\[
a=\frac{x+y}{2},\qquad
b=\frac{x-y}{2}.
\]

Because every `(x,y)` can be represented, the two vectors span the entire plane.

## 3. Linear independence

Vectors `v₁,...,vₖ` are called **linearly independent** if the equation:

\[
a_1v_1+\cdots+a_kv_k=0
\]

has only the solution:

\[
a_1=a_2=\cdots=a_k=0.
\]

If there exists a solution where at least one coefficient is nonzero, the vectors are linearly dependent.

Intuition: in a linearly independent set, no vector can be formed as a linear combination of the remaining vectors.

### Dependence example

In `\mathbb R^2`, consider:

\[
v_1=(1,2),\qquad v_2=(2,4).
\]

We have `v₂=2v₁`, so:

\[
-2v_1+v_2=0
\]

with coefficients not all equal to 0. The two vectors are linearly dependent.

### Independence example

The two vectors `(1,1)` and `(1,−1)` are linearly independent because:

\[
a(1,1)+b(1,-1)=(0,0)
\]

leads to:

\[
a+b=0,\qquad a-b=0,
\]

and the unique solution is `a=b=0`.

## 4. Definition of a basis

A set of vectors `B={v₁,...,vₙ}` is a **basis** of a vector space `V` if it simultaneously satisfies two conditions:

1. `B` spans `V`.
2. `B` is linearly independent.

Written compactly:

\[
\boxed{B\text{ is a basis of }V
\iff \operatorname{span}(B)=V
\text{ and }B\text{ is linearly independent}.}
\]

The two conditions serve two different roles:

- The spanning condition ensures no vector in the space is missed.
- The independence condition ensures there are no redundant vectors and representations are not duplicated.

A set that spans yet is dependent may contain redundant vectors. A set that is independent yet does not span all of `V` is only part of a basis, not yet a basis of `V`.

## 5. Why are coordinates in a basis unique?

Suppose `B={v₁,...,vₙ}` is a basis of `V`. Because `B` spans `V`, every `v∈V` has at least one representation:

\[
v=a_1v_1+\cdots+a_nv_n.
\]

We prove that this representation is unique.

Suppose there is also another representation:

\[
v=b_1v_1+\cdots+b_nv_n.
\]

Subtracting the two equations:

\[
(a_1-b_1)v_1+\cdots+(a_n-b_n)v_n=0.
\]

Because the basis vectors are linearly independent, all coefficients must equal 0:

\[
a_i-b_i=0\quad\text{for all }i.
\]

It follows that `aᵢ=bᵢ` for all `i`. Thus the representation in a basis exists and is unique.

This is why we can use a tuple of `n` numbers to represent a vector in an `n`-dimensional space accurately.

## 6. Coordinates of a vector with respect to a basis

Given an ordered basis:

\[
B=(v_1,v_2,\ldots,v_n).
\]

For each `v∈V`, the unique representation is:

\[
v=a_1v_1+a_2v_2+\cdots+a_nv_n.
\]

We call the tuple of coefficients:

\[
\boxed{
[v]_B=\begin{bmatrix}
a_1\\a_2\\\vdots\\a_n
\end{bmatrix}
}
\]

the **coordinate vector** of `v` with respect to the basis `B`.

Note: `v` is an element of the vector space `V`; `[v]B` is the column of numbers representing that element with respect to an ordered basis. If the basis is changed, the geometric vector `v` does not change, but the coordinate column can change.

The order of vectors in the basis is important. If `v₁` and `v₂` are swapped, the order of components in the coordinate column changes accordingly.

## 7. Coordinate calculation example in `\mathbb R^2`

Given the basis:

\[
B=((1,1),(1,-1)).
\]

Find the coordinates of:

\[
v=(5,1).
\]

We need to find `a,b` such that:

\[
(5,1)=a(1,1)+b(1,-1).
\]

This gives the system:

\[
\begin{cases}
a+b=5,\\
a-b=1.
\end{cases}
\]

Adding the two equations gives `2a=6`, so `a=3`. Substituting into the first equation gives `b=2`.

Thus:

\[
\boxed{[v]_B=\begin{bmatrix}3\\2\end{bmatrix}.}
\]

Check:

\[
3(1,1)+2(1,-1)=(5,1).
\]

## 8. Standard and non-standard bases

In `\mathbb R^n`, the **standard basis** is:

\[
e_1=(1,0,\ldots,0),\quad
e_2=(0,1,\ldots,0),\quad\ldots,\quad
e_n=(0,0,\ldots,1).
\]

With this basis, the coordinates of a vector are simply its familiar components:

\[
v=(x_1,\ldots,x_n)
\quad\Longrightarrow\quad
[v]_{std}=\begin{bmatrix}x_1\\\vdots\\x_n\end{bmatrix}.
\]

However, a space can have many different bases. A non-standard basis sometimes describes the structure of a problem better, such as principal directions of data, oscillation modes, or independent components of a model.

## 9. Bases of familiar vector spaces

### 9.1. The space `\mathbb R^n`

The standard basis of `\mathbb R^n` consists of `n` unit vectors, so:

\[
\dim(\mathbb R^n)=n.
\]

### 9.2. Polynomial space

Let `P₂` be the space of real polynomials of degree at most 2:

\[
P_2=\{a+bx+cx^2:a,b,c\in\mathbb R\}.
\]

A basis is:

\[
B=(1,x,x^2).
\]

Every polynomial in `P₂` has a unique representation:

\[
p(x)=a\cdot1+b\cdot x+c\cdot x^2.
\]

Therefore:

\[
[p]_B=\begin{bmatrix}a\\b\\c\end{bmatrix},
\qquad \dim(P_2)=3.
\]

### 9.3. Matrix space

The space `M_{2×2}(\mathbb R)` consists of real `2×2` matrices. A basis is:

\[
E_{11}=\begin{bmatrix}1&0\\0&0\end{bmatrix},\quad
E_{12}=\begin{bmatrix}0&1\\0&0\end{bmatrix},
\]

\[
E_{21}=\begin{bmatrix}0&0\\1&0\end{bmatrix},\quad
E_{22}=\begin{bmatrix}0&0\\0&1\end{bmatrix}.
\]

Every matrix:

\[
A=\begin{bmatrix}a&b\\c&d\end{bmatrix}
=aE_{11}+bE_{12}+cE_{21}+dE_{22}.
\]

Hence:

\[
\dim(M_{2\times2}(\mathbb R))=4.
\]

## 10. Dimension of a vector space

If `V` has a basis of `n` vectors and every basis of `V` has the same number of elements, that number `n` is called the **dimension** of `V`:

\[
\boxed{\dim(V)=n.}
\]

A fundamental theorem of linear algebra guarantees that every basis of a finite-dimensional vector space has the same number of elements. Therefore dimension is a property of the space, independent of the chosen basis.

Examples:

| Space | A basis | Dimension |
|---|---|---:|
| `\mathbb R^2` | `((1,0),(0,1))` | 2 |
| `\mathbb R^3` | Three unit vectors | 3 |
| `P₂` | `(1,x,x²)` | 3 |
| `M_{2×2}(\mathbb R)` | `(E₁₁,E₁₂,E₂₁,E₂₂)` | 4 |
| `P_n` | `(1,x,...,xⁿ)` | `n+1` |

The space consisting only of the zero vector `{0}` has the empty basis and dimension 0.

## 11. Consequences regarding dimension

For a finite-dimensional space `V` of dimension `n`:

- Every set of more than `n` vectors is linearly dependent.
- Every linearly independent set has at most `n` vectors.
- Every set spanning `V` must have at least `n` vectors.
- A set of exactly `n` vectors is a basis if it is linearly independent.
- A set of exactly `n` vectors is a basis if it spans `V`.

The last two criteria are very useful in computation: once the dimension is known to be `n`, only one of the two properties needs to be checked for a set of exactly `n` vectors.

### Intuition of the exchange lemma

If a set has `n` linearly independent vectors in an `n`-dimensional space, no `(n+1)`-th independent vector can be added; at the same time, the set already has enough vectors to span the entire space. Conversely, if `n` vectors span `V`, no vector can be a linear combination of the remaining vectors, since dropping the redundant vector would still span `V` with fewer than `n` vectors, contradicting the dimension.

## 12. Testing whether a set of vectors is a basis

Suppose there are `n` vectors in `\mathbb R^n`:

\[
v_1,\ldots,v_n.
\]

Form the matrix `A` whose columns are these vectors:

\[
A=\begin{bmatrix}|&|&&|\\v_1&v_2&\cdots&v_n\\|&|&&|\end{bmatrix}.
\]

The columns of `A` form a basis of `\mathbb R^n` if and only if `A` is invertible. Equivalent conditions:

\[
\det(A)\ne0
\]

\[
\operatorname{rank}(A)=n
\]

\[
\text{the columns of }A\text{ are linearly independent}
\]

\[
\text{the columns of }A\text{ span }\mathbb R^n.
\]

If the number of vectors differs from the dimension or the vectors lie in another space, we use matrix rank to test independence and spanning rather than relying only on a square determinant.

### Example

Given:

\[
v_1=\begin{bmatrix}1\\2\end{bmatrix},\qquad
v_2=\begin{bmatrix}3\\1\end{bmatrix}.
\]

Matrix with these two columns:

\[
A=\begin{bmatrix}1&3\\2&1\end{bmatrix}.
\]

Determinant:

\[
\det(A)=1\cdot1-3\cdot2=-5\ne0.
\]

Thus the two vectors are linearly independent and form a basis of `\mathbb R²`.

## 13. Finding a basis via Gaussian elimination

Given a set of vectors that may contain redundant vectors, we arrange the vectors as columns of a matrix and reduce the matrix to echelon form using elementary row operations.

The columns corresponding to the pivot positions in the original matrix form a basis for the column space. The number of pivots equals the matrix rank and the number of vectors in the resulting basis.

For example, consider three vectors in `\mathbb R^3`:

\[
v_1=\begin{bmatrix}1\\0\\1\end{bmatrix},\quad
v_2=\begin{bmatrix}0\\1\\1\end{bmatrix},\quad
v_3=\begin{bmatrix}1\\1\\2\end{bmatrix}.
\]

We notice that:

\[
v_3=v_1+v_2.
\]

Therefore the three vectors are linearly dependent. The two vectors `v₁,v₂` are independent and span the same column space; a basis is:

\[
B=(v_1,v_2),\qquad \dim(\operatorname{span}\{v_1,v_2,v_3\})=2.
\]

## 14. Coordinates and linear operations

Given an ordered basis `B=(v₁,...,vₙ)`. If:

\[
u=\sum_{i=1}^na_iv_i,\qquad
v=\sum_{i=1}^nb_iv_i,
\]

then:

\[
[u+v]_B=[u]_B+[v]_B.
\]

For a scalar `c`:

\[
[cu]_B=c[u]_B.
\]

Hence the coordinate mapping:

\[
\phi_B:V\to\mathbb F^n,\qquad
\phi_B(v)=[v]_B
\]

is a **linear isomorphism** when `V` has a finite basis `B`. It preserves addition and scalar multiplication, and is a bijection.

This allows converting problems in `V` into problems on columns of numbers in `\mathbb F^n` without losing information.

## 15. Basis matrix and how to find coordinates

In `\mathbb R^n`, write the basis vectors in standard coordinates and place them as the columns of a matrix:

\[
B=\begin{bmatrix}|&|&&|\\
b_1&b_2&\cdots&b_n\\
|&|&&|
\end{bmatrix}.
\]

If `x` is the standard coordinate column of a vector `v`, and `c=[v]_B` is the coordinate column with respect to the basis `B`, then:

\[
\boxed{x=Bc.}
\]

If `B` is a basis, this matrix is invertible and:

\[
\boxed{[v]_B=c=B^{-1}x.}
\]

In numerical practice, we usually solve the linear system `Bc=x` using Gaussian elimination or matrix factorization instead of explicitly computing the inverse matrix.

## 16. Changing coordinates between two bases

Given two bases `B=(b₁,...,bₙ)` and `C=(c₁,...,cₙ)` of `\mathbb R^n`. Let the matrices whose columns are the standard coordinates of the vectors in the two bases be `B` and `C`, respectively.

For the same vector `v`:

\[
v=B[v]_B=C[v]_C.
\]

It follows that:

\[
\boxed{[v]_C=C^{-1}B[v]_B.}
\]

The matrix:

\[
P_{C\leftarrow B}=C^{-1}B
\]

is called the **change-of-basis matrix from basis `B` to basis `C`**. It transforms a coordinate column in `B` into a coordinate column in `C`.

### Change-of-basis example

Take `B` to be the standard basis of `\mathbb R²` and:

\[
C=((1,1),(1,-1)),\qquad
C=\begin{bmatrix}1&1\\1&-1\end{bmatrix}.
\]

We have:

\[
C^{-1}=\frac12\begin{bmatrix}1&1\\1&-1\end{bmatrix}.
\]

Because `B=I`, the transition matrix from standard coordinates to coordinates in `C` is:

\[
P_{C\leftarrow B}=C^{-1}.
\]

For `v=(5,1)`, the standard coordinates are:

\[
[v]_B=\begin{bmatrix}5\\1\end{bmatrix}.
\]

Therefore:

\[
[v]_C=
\frac12\begin{bmatrix}1&1\\1&-1\end{bmatrix}
\begin{bmatrix}5\\1\end{bmatrix}
=\begin{bmatrix}3\\2\end{bmatrix}.
\]

The result matches the direct linear combination solution from the previous section.

## 17. Dimension of subspaces

If `W` is a subspace of a finite-dimensional space `V`, every linearly independent set in `W` is also independent in `V`. Therefore:

\[
\boxed{\dim(W)\le\dim(V).}
\]

If `W₁` and `W₂` are two finite-dimensional subspaces of `V`, we have the formula:

\[
\boxed{
\dim(W_1+W_2)
=\dim(W_1)+\dim(W_2)-\dim(W_1\cap W_2).
}
\]

Here:

\[
W_1+W_2=\{u+v:u\in W_1,v\in W_2\}.
\]

If `W₁∩W₂={0}`, the sum is a direct sum and:

\[
\dim(W_1\oplus W_2)
=\dim(W_1)+\dim(W_2).
\]

## 18. Matrix rank and the rank–nullity theorem

For a matrix `A` representing a linear map:

\[
A:\mathbb F^n\to\mathbb F^m,
\]

the **column space** of `A` is the image of the map, while the **null space** (kernel) is:

\[
\ker(A)=\{x\in\mathbb F^n:Ax=0\}.
\]

The matrix rank `rank(A)` is the dimension of the column space. The **rank–nullity theorem** states:

\[
\boxed{\operatorname{rank}(A)+\dim\ker(A)=n.}
\]

The dimension of the domain equals the sum of the dimensions of the image and the kernel. This is an important tool for determining the number of free variables of a linear system and the dimension of the solution space.

For example, if `A` has 5 columns and rank 3, then:

\[
\dim\ker(A)=5-3=2.
\]

The homogeneous system `Ax=0` has two free variables in a basis of the solution space.

## 19. Infinite-dimensional spaces

Not every vector space has a finite basis. For example, the space of all real polynomials:

\[
P=\{a_0+a_1x+\cdots+a_kx^k:k\ge0\}
\]

has the basis:

\[
\{1,x,x^2,x^3,\ldots\}.
\]

This set has infinitely many elements, yet each individual polynomial is only a finite linear combination of the basis elements. This space has countably infinite dimension.

In computer problems with finite-dimensional vectors, we usually work in `\mathbb R^n` or another finite-dimensional space. However, the idea of a basis still extends to function spaces and infinite-dimensional models, with additional convergence considerations.

## 20. Applications in computer science

### Data representation

A record consisting of `n` numerical features can be represented by a vector in `\mathbb R^n`. The chosen basis determines the coordinate axes to describe the data. If an appropriate basis is chosen, components can become easier to interpret or process.

### Graphics and geometry

In 2D/3D graphics, coordinates in the world basis, camera basis, or object basis allow transforming the same point between reference frames. Change-of-basis matrices are building blocks of coordinate transformations.

### Machine learning and dimensionality reduction

Algorithms such as principal component analysis (PCA) find orthogonal directions that capture most of the data variance. These directions form a new basis in feature space; projecting data onto the top few directions reduces dimensionality.

### Solving linear systems

When representing a problem as `Ax=b`, dimension and rank indicate whether the system has a solution, whether the solution is unique, and how many degrees of freedom exist. Choosing an appropriate basis for the column space or null space can help analyze the solution structure.

### Signal compression and representation

A finite signal can be represented in a Fourier basis, wavelet basis, or other bases. Coordinate coefficients indicate the contribution of each basis component. Choosing a suitable basis can make the representation sparser and aid compression.

## 21. Common mistakes

| Mistake | Why is it wrong or incomplete? | How to fix |
|---|---|---|
| Checking only that a set of vectors spans the space | A spanning set can contain redundant and dependent vectors | Also check linear independence |
| Checking only linear independence | An independent set may not span the whole space | Check both conditions of a basis |
| Assuming a basis is unique | A space can have many bases | Distinguish a specific basis from the invariant dimension |
| Treating coordinates as the vector itself | Coordinates depend on the basis and basis ordering | Explicitly write `[v]B` or `[v]C` |
| Changing basis order without changing coordinate order | Each component is tied to a specific basis vector | Maintain consistent ordering throughout all calculations |
| Using the determinant for non-square matrices | The determinant is defined only for square matrices | Use rank and Gaussian elimination in the general case |
| Confusing the basis matrix with the change-of-basis matrix | One matrix holds the basis vectors; the transition matrix also depends on the transition direction | Write `P_{C←B}=C⁻¹B` explicitly |
| Multiplying the transition matrix in the wrong direction | May convert from `C` to `B` instead of `B` to `C` | Check the formula `v=B[v]B=C[v]C` |
| Treating multiple data records as independent dimensions | Features can be linearly dependent | Compute rank and check relations among columns |
| Forgetting the finite-dimensional assumption | Certain vector-counting results require the finite-dimensional assumption | State the scope and assumptions clearly before applying |

## 22. Procedure for finding a basis and coordinates

When given a set of vectors or asked to represent a vector in a basis, proceed as follows:

1. **Identify the space:** state the scalar field and element type, such as `\mathbb R^n`, polynomials, or matrices.
2. **Identify the set of vectors:** specify the order of vectors if coordinates are being considered.
3. **Check independence:** solve the homogeneous linear combination equation equal to 0 or perform Gaussian elimination.
4. **Check spanning:** determine the rank and compare with the dimension of the target space.
5. **Conclude a basis:** conclude only when both conditions hold, or use the `n`-vector criterion in an `n`-dimensional space.
6. **Form the basis matrix:** place the basis vectors as columns in the exact order.
7. **Find coordinates:** solve `Bc=x` to find the coefficient column `c`.
8. **Change basis if needed:** use `P_{C←B}=C⁻¹B` to convert the coordinate column from `B` to `C`.
9. **Verify:** substitute the coordinates back into the linear combination to confirm the original vector is recovered.
10. **Interpret dimension:** relate the number of basis vectors to the dimension and rank of the matrix.

Before concluding, ask yourself:

- Does the set of vectors span the entire space under consideration?
- Is there any nontrivial linear combination equal to the zero vector?
- Has the basis been ordered clearly?
- Which basis does the coordinate column belong to?
- Was the basis matrix formed with vectors as columns or rows, and are the formulas consistent with that choice?
- Does the coordinate result reconstruct the original vector accurately?

## 23. Key takeaways

- A basis is a set of vectors that both spans the entire space and is linearly independent.
- Every vector in a finite-dimensional space has a unique representation with respect to a chosen basis.
- The coordinate column `[v]B` is the tuple of coefficients of the representation in the ordered basis `B`.
- Dimension is the number of elements in every basis of a finite-dimensional space and is independent of the basis.
- In `\mathbb R^n`, `n` vectors form a basis if and only if the matrix with those vectors as columns has rank `n` (equivalently, nonzero determinant).
- The basis matrix `B` transforms coordinates in `B` into standard coordinates via `x=B[v]B`.
- Changing from basis `B` to `C` uses `[v]C=C⁻¹B[v]B`.
- For subspaces, `dim(W)≤dim(V)` and `dim(W₁+W₂)=dim(W₁)+dim(W₂)−dim(W₁∩W₂)`.
- The rank–nullity theorem: `rank(A)+dim ker(A)=n` where `n` is the number of columns of `A`.
- Bases enable representing, transforming, and solving problems in graphics, machine learning, signal processing, and linear systems.

# Change of basis and similarity transformations

A linear transformation is a mathematical object independent of how we record coordinates. When a different basis is chosen, the coordinates of vectors change and the matrix representing the transformation also changes. However, the linear map acting on the vectors remains unchanged. Understanding this relationship helps us convert between representations, choose a convenient basis for computation, and recognize when two matrices actually describe the same map.

A change-of-basis matrix records how coordinates in the new basis are expressed in the old basis. If a map `T:V→W` has matrix A in the old bases, and `P_V` and `P_W` are the coordinate transition matrices of the domain and codomain, then the matrix of the same map in the new bases is:

\[
\boxed{A_{\text{new}}=P_W^{-1}A_{\text{old}}P_V.}
\]

For a transformation from space V to V itself using the same new basis for both input and output, the formula becomes:

\[
\boxed{A_{\text{new}}=P^{-1}AP.}
\]

This is a similarity transformation. Similar matrices can differ entry by entry yet still represent the same linear transformation in different bases.

This lesson belongs to the **Matrices and Linear Systems** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. We will construct coordinates with respect to a basis, change-of-basis matrices, derive the change-of-representation formula for general maps and the similarity case, and work through fully computed examples.

After this lesson, you can:

- Write the coordinates of a vector with respect to a basis.
- Form a matrix whose columns are the coordinates of the new basis vectors in the old basis.
- Convert the coordinates of a vector between two bases.
- Derive and apply the formula `A_new=P_W⁻¹A_oldP_V`.
- Distinguish changing bases in the domain from changing bases in the codomain.
- Recognize the similar matrix case `P⁻¹AP`.
- Check quantities invariant under similarity.
- Explain why changing the representation matrix does not change the linear map.

## 1. Vectors and coordinates depend on the basis

Let V be an n-dimensional vector space over a field, such as `ℝ`. An ordered basis of V is:

\[
B=(b_1,b_2,\ldots,b_n).
\]

Every vector `v∈V` has a unique representation as a linear combination of the basis vectors:

\[
v=x_1b_1+x_2b_2+\cdots+x_nb_n.
\]

The coefficients `x₁,...,xₙ` form the **coordinate vector of v with respect to basis B**:

\[
\boxed{[v]_B=
\begin{bmatrix}x_1\\x_2\\\vdots\\x_n\end{bmatrix}.}
\]

Coordinates are a way of describing a vector in a specific basis. The same vector can have different coordinate tuples when using different bases.

### Example in the plane

In `ℝ²`, consider the standard basis:

\[
E=(e_1,e_2)=((1,0),(0,1)).
\]

With `v=(3,2)`, we have:

\[
[v]_E=\begin{bmatrix}3\\2\end{bmatrix}.
\]

Consider another basis:

\[
B=(b_1,b_2)=((1,1),(1,-1)).
\]

We find `a,b` such that:

\[
(3,2)=a(1,1)+b(1,-1).
\]

Comparing components:

\[
a+b=3,\qquad a-b=2.
\]

It follows that `a=5/2`, `b=1/2`, so:

\[
[v]_B=\begin{bmatrix}5/2\\1/2\end{bmatrix}.
\]

The two coordinate columns differ yet represent the same geometric vector `(3,2)`.

## 2. Matrix of a new basis

Suppose E is the old basis of V and B is the new basis:

\[
E=(e_1,\ldots,e_n),\qquad
B=(b_1,\ldots,b_n).
\]

The transition matrix from B-coordinates to E-coordinates is formed by placing the coordinates of the new basis vectors with respect to E as columns:

\[
\boxed{
P_{E\leftarrow B}=
\begin{bmatrix}
|&|&&|\\
[b_1]_E&[b_2]_E&\cdots&[b_n]_E\\
|&|&&|
\end{bmatrix}.
}
\]

For every vector v:

\[
\boxed{[v]_E=P_{E\leftarrow B}[v]_B.}
\]

The arrow notation reminds us that the matrix takes coordinates in B and returns coordinates in E.

Since B is a basis, the columns of P are linearly independent. Therefore P is invertible and:

\[
\boxed{[v]_B=P_{E\leftarrow B}^{-1}[v]_E.}
\]

The inverse matrix converts coordinates in the opposite direction, from E to B.

### Example of forming a change-of-basis matrix

With the standard basis `E=((1,0),(0,1))` and basis:

\[
B=((1,1),(1,-1)),
\]

we have:

\[
[b_1]_E=\begin{bmatrix}1\\1\end{bmatrix},\qquad
[b_2]_E=\begin{bmatrix}1\\-1\end{bmatrix}.
\]

Therefore:

\[
P_{E\leftarrow B}=
\begin{bmatrix}1&1\\1&-1\end{bmatrix}.
\]

The determinant equals `−2`, which is nonzero, so P is invertible. The inverse is:

\[
P_{E\leftarrow B}^{-1}=
\begin{bmatrix}
1/2&1/2\\
1/2&-1/2
\end{bmatrix}.
\]

Applying to `v=(3,2)`:

\[
[v]_B=P^{-1}[v]_E
=\begin{bmatrix}
1/2&1/2\\1/2&-1/2
\end{bmatrix}
\begin{bmatrix}3\\2\end{bmatrix}
=\begin{bmatrix}5/2\\1/2\end{bmatrix}.
\]

The result matches the direct solution in the previous section.

## 3. Rule for converting coordinates between any two bases

Suppose E, B, and C are three bases of the same space V. If the transition matrices from B and C to E are already known, then:

\[
[v]_E=P_{E\leftarrow B}[v]_B
\]

and:

\[
[v]_E=P_{E\leftarrow C}[v]_C.
\]

It follows that:

\[
P_{E\leftarrow B}[v]_B
=P_{E\leftarrow C}[v]_C.
\]

Multiply on the left by `P_{E←C}^{−1}`:

\[
\boxed{
[v]_C=P_{E\leftarrow C}^{-1}P_{E\leftarrow B}[v]_B.
}
\]

Thus the direct transition matrix from B to C is:

\[
\boxed{P_{C\leftarrow B}
=P_{E\leftarrow C}^{-1}P_{E\leftarrow B}.}
\]

The intermediate space E can be the standard basis or another convenient basis. The result does not depend on which intermediate basis we choose, as long as the matrices are defined consistently.

## 4. Matrix representing a linear map

Given two finite-dimensional vector spaces V and W, with bases:

\[
B=(b_1,\ldots,b_n)\text{ of }V,
\]

\[
C=(c_1,\ldots,c_m)\text{ of }W.
\]

For a linear map `T:V→W`, the matrix representing T with respect to B in the domain and C in the codomain, denoted:

\[
\boxed{[T]_{C\leftarrow B},}
\]

is the m×n matrix satisfying:

\[
\boxed{[T(v)]_C=[T]_{C\leftarrow B}[v]_B.}
\]

The j-th column of the matrix is the coordinates of the image of basis vector `bⱼ` with respect to C:

\[
\boxed{
[T]_{C\leftarrow B}=
\begin{bmatrix}
|&|&&|\\
[T(b_1)]_C&[T(b_2)]_C&\cdots&[T(b_n)]_C\\
|&|&&|
\end{bmatrix}.
}
\]

This is how to construct the matrix directly from the definition: apply T to each basis vector of the domain, then write the result in the basis of the codomain.

## 5. Deriving the general change-of-representation formula

Suppose we already know the matrix of T with respect to two old bases `B₀` of V and `C₀` of W:

\[
A_{\text{old}}=[T]_{C_0\leftarrow B_0}.
\]

We want to switch to new bases B of V and C of W. Define:

\[
P_V=P_{B_0\leftarrow B},
\]

where the columns of `P_V` are the coordinates of the vectors of B with respect to the old basis `B₀`. Similarly:

\[
P_W=P_{C_0\leftarrow C},
\]

where the columns of `P_W` are the coordinates of the vectors of C with respect to `C₀`.

For an input vector v, its coordinates in the old basis are:

\[
[v]_{B_0}=P_V[v]_B.
\]

Apply the old matrix of T:

\[
[T(v)]_{C_0}=A_{\text{old}}[v]_{B_0}
=A_{\text{old}}P_V[v]_B.
\]

Convert the output coordinates from `C₀` to C:

\[
[T(v)]_C=P_W^{-1}[T(v)]_{C_0}.
\]

Substitute the expression obtained above:

\[
[T(v)]_C=P_W^{-1}A_{\text{old}}P_V[v]_B.
\]

By the definition of the new matrix, the factor multiplying `[v]_B` is precisely `A_new`. Therefore:

\[
\boxed{
A_{\text{new}}=P_W^{-1}A_{\text{old}}P_V.
}
\]

### Meaning of each factor

When applying the new matrix to the input coordinates in B, we execute in the order:

1. `P_V`: convert input coordinates from the new basis B to the old basis `B₀`.
2. `A_old`: execute the map T in the old representation.
3. `P_W⁻¹`: convert output coordinates from the old basis `C₀` to the new basis C.

Therefore the multiplication order is `P_W⁻¹ A_old P_V`. The change matrix on the output stands on the left; the change matrix on the input stands on the right.

## 6. General example with different domain and codomain bases

Consider the map:

\[
T:\mathbb R^2\to\mathbb R^2,
\qquad T(x,y)=(x+y,2y).
\]

In the standard basis E on both sides, the matrix is:

\[
A_E=\begin{bmatrix}1&1\\0&2\end{bmatrix}.
\]

Choose a new basis for the domain:

\[
B=((1,1),(1,0)),
\]

and a new basis for the codomain:

\[
C=((1,0),(1,1)).
\]

Input coordinate transition matrix:

\[
P_V=P_{E\leftarrow B}
=\begin{bmatrix}1&1\\1&0\end{bmatrix}.
\]

Output coordinate transition matrix:

\[
P_W=P_{E\leftarrow C}
=\begin{bmatrix}1&1\\0&1\end{bmatrix}.
\]

We have:

\[
P_W^{-1}=\begin{bmatrix}1&-1\\0&1\end{bmatrix}.
\]

Apply the formula:

\[
\begin{aligned}
A_{C\leftarrow B}
&=P_W^{-1}A_EP_V\\
&=\begin{bmatrix}1&-1\\0&1\end{bmatrix}
\begin{bmatrix}1&1\\0&2\end{bmatrix}
\begin{bmatrix}1&1\\1&0\end{bmatrix}\\
&=\boxed{\begin{bmatrix}0&1\\2&0\end{bmatrix}}.
\end{aligned}
\]

Verify by applying T to each basis vector of B:

\[
T(1,1)=(2,2)=0(1,0)+2(1,1),
\]

\[
T(1,0)=(1,0)=1(1,0)+0(1,1).
\]

The two columns of the new matrix are respectively:

\[
\begin{bmatrix}0\\2\end{bmatrix},
\qquad
\begin{bmatrix}1\\0\end{bmatrix}.
\]

They equal the coordinates of `T(b₁)` and `T(b₂)` with respect to C. This example shows we can change the input and output bases independently of each other.

## 7. Same-space case: similarity transformations

Suppose `T:V→V` is a linear transformation on the same space V. We use the old basis E for both input and output, then switch to the new basis B also used on both sides.

Then the two change-of-basis matrices are the same:

\[
P_V=P_W=P.
\]

The general formula becomes:

\[
\boxed{A_B=P^{-1}A_EP.}
\]

Two matrices A and `P⁻¹AP` are called **similar**. They are two coordinate representations of the same linear transformation in two different bases.

### Example: diagonal matrix emerging after a change of basis

Consider:

\[
T:\mathbb R^2\to\mathbb R^2,
\qquad T(x,y)=(x+y,2y).
\]

Matrix in the standard basis:

\[
A_E=\begin{bmatrix}1&1\\0&2\end{bmatrix}.
\]

Choose a new basis:

\[
B=(b_1,b_2)=((1,0),(1,1)).
\]

Change-of-basis matrix:

\[
P=\begin{bmatrix}1&1\\0&1\end{bmatrix},
\qquad
P^{-1}=\begin{bmatrix}1&-1\\0&1\end{bmatrix}.
\]

Compute:

\[
\begin{aligned}
A_B&=P^{-1}A_EP\\
&=\begin{bmatrix}1&-1\\0&1\end{bmatrix}
\begin{bmatrix}1&1\\0&2\end{bmatrix}
\begin{bmatrix}1&1\\0&1\end{bmatrix}\\
&=\boxed{\begin{bmatrix}1&0\\0&2\end{bmatrix}}.
\end{aligned}
\]

We can also verify directly:

\[
T(b_1)=T(1,0)=(1,0)=b_1,
\]

\[
T(b_2)=T(1,1)=(2,2)=2b_2.
\]

Therefore in basis B, T merely multiplies the first coordinate by 1 and the second coordinate by 2. The matrix becomes a diagonal matrix, even though the map T has not changed at all.

## 8. Why does the new matrix still represent the same map?

A direct check is to start with a vector v and compare the two computation paths.

**Using the old bases:**

\[
[v]_{B_0}\xrightarrow{A_{\text{old}}}[T(v)]_{C_0}.
\]

**Using the new bases:**

\[
[v]_B\xrightarrow{P_V}[v]_{B_0}
\xrightarrow{A_{\text{old}}}[T(v)]_{C_0}
\xrightarrow{P_W^{-1}}[T(v)]_C.
\]

The second path is represented by the product:

\[
P_W^{-1}A_{\text{old}}P_V.
\]

Since both paths start from the same vector v and end at the coordinates of the same vector `T(v)`, the new matrix does not describe a new map. It simply records the same map using different coordinate systems.

## 9. Quantities invariant under similarity

If:

\[
B=P^{-1}AP
\]

with P invertible, then A and B share many identical algebraic properties.

### Determinant

\[
\begin{aligned}
\det(B)
&=\det(P^{-1}AP)\\
&=\det(P^{-1})\det(A)\det(P)\\
&=\det(A).
\end{aligned}
\]

Since `det(P⁻¹)det(P)=1`, the determinant does not change.

### Trace

The trace of a matrix is the sum of the elements on the main diagonal. Using the property `tr(XY)=tr(YX)`:

\[
\begin{aligned}
\operatorname{tr}(P^{-1}AP)
&=\operatorname{tr}(APP^{-1})\\
&=\operatorname{tr}(A).
\end{aligned}
\]

Therefore the trace also does not change.

### Characteristic polynomial and eigenvalues

\[
\begin{aligned}
\det(\lambda I-B)
&=\det(\lambda I-P^{-1}AP)\\
&=\det(P^{-1}(\lambda I-A)P)\\
&=\det(\lambda I-A).
\end{aligned}
\]

Both matrices have the same characteristic polynomial and the same eigenvalues, including algebraic multiplicity.

### Rank and invertibility

Left or right multiplication by an invertible matrix does not change rank, so:

\[
\operatorname{rank}(P^{-1}AP)=\operatorname{rank}(A).
\]

In particular, A is invertible if and only if B is invertible.

| Quantity | Preserved under similarity? |
|---|---|
| Determinant | Yes |
| Trace | Yes |
| Characteristic polynomial | Yes |
| Eigenvalues and algebraic multiplicity | Yes |
| Rank | Yes |
| Invertibility | Yes |
| Specific matrix entries | Not necessarily |
| Coordinates of an eigenvector | Change with the basis |

## 10. Eigenbasis and diagonalization

Changing bases can make the representation matrix simpler. An important case is choosing a basis consisting of eigenvectors of T.

If a matrix A has n linearly independent eigenvectors `v₁,...,vₙ`, form P by placing those eigenvectors as columns:

\[
P=\begin{bmatrix}|&|&&|\\v_1&v_2&\cdots&v_n\\|&|&&|\end{bmatrix}.
\]

Let the corresponding eigenvalues be `λ₁,...,λₙ`. Then:

\[
AP=P\begin{bmatrix}
\lambda_1&&0\\
&\ddots&\\
0&&\lambda_n
\end{bmatrix}.
\]

Since P is invertible:

\[
\boxed{P^{-1}AP=D,}
\]

where D is the diagonal matrix containing the eigenvalues. We say A is **diagonalizable**.

Not every matrix is diagonalizable. An n×n matrix is diagonalizable over the field under consideration if and only if there are enough n linearly independent eigenvectors. Changing bases always gives a similar matrix, but only some matrices can be reduced to diagonal form.

### Application of diagonal form

If `A=PDP⁻¹`, then:

\[
A^k=PD^kP^{-1}.
\]

Since powers of a diagonal matrix are computed by raising each diagonal element to the k-th power, computing `A^k` can become much simpler. This is useful in discrete dynamical systems, linear recurrences, and analyzing iterative processes.

## 11. Representation matrix of the same map when changing only one side

In the case `T:V→W` with distinct V and W, one can:

- Change only the basis in the domain: `P_W=I`, so `A_new=A_oldP_V`.
- Change only the basis in the codomain: `P_V=I`, so `A_new=P_W⁻¹A_old`.
- Change both sides: `A_new=P_W⁻¹A_oldP_V`.

The two changes play different roles. Changing the input basis alters how vectors fed into T are represented; changing the output basis alters how result vectors are recorded. For a map between two different spaces, do not arbitrarily replace the general formula with `P⁻¹AP` if the two transition matrices are not the same P.

## 12. Procedure for changing basis in practice

When a problem asks to represent the same map in new bases, follow these steps:

1. **State the spaces clearly:** identify `T:V→W`, dimensions of the domain and codomain.
2. **Record old and new bases:** distinguish the bases used for input and the bases used for output.
3. **Form transition matrices:** each column is the coordinates of a new basis vector in the old basis.
4. **Check invertibility:** columns must be linearly independent; compute the determinant or find the inverse.
5. **Identify the old matrix:** follow the convention `[T]_{C₀←B₀}` accurately.
6. **Use the correct formula:** `P_W⁻¹ A_old P_V`.
7. **Check a few basis vectors:** apply T to each vector of the new domain basis and write the result in the new codomain basis.
8. **If it is a map V→V with the same change of basis:** use `P⁻¹AP` and recognize this as a similarity transformation.
9. **Check invariants when appropriate:** for similarity, compare determinant, trace, rank, or characteristic polynomial.
10. **Interpret:** clearly state that the matrix changed, while the linear map did not change.

| Situation | Formula |
|---|---|
| Convert vector coordinates from B to E | `[v]_E=P_{E←B}[v]_B` |
| Convert vector coordinates from E to B | `[v]_B=P_{E←B}⁻¹[v]_E` |
| Change domain and codomain bases | `A_new=P_W⁻¹A_oldP_V` |
| Same space, same basis change on both sides | `A_new=P⁻¹A_oldP` |
| Change domain basis only | `A_new=A_oldP_V` |
| Change codomain basis only | `A_new=P_W⁻¹A_old` |

## 13. Common mistakes

- **Confusing the columns of the transition matrix:** the columns must be the coordinates of the new basis vectors in the old basis, not vice versa.
- **Using the wrong matrix direction:** P converts new coordinates to old coordinates; `P⁻¹` converts old coordinates to new coordinates under the convention defined above.
- **Reversing the product order:** the general formula is `P_W⁻¹A_oldP_V`; the domain matrix sits on the right and the inverse codomain matrix sits on the left.
- **Using the same P on both sides without justification:** if V and W have different new bases, `P_V` and `P_W` must be formed separately.
- **Treating change of basis as changing the map:** the map T stays the same; only coordinates and the representation matrix change.
- **Confusing the change-of-basis matrix with the matrix representing T:** P describes coordinate change; A describes the linear map.
- **Not checking that P is invertible:** a set of vectors does not form a basis if the vectors are linearly dependent.
- **Concluding any two matrices with the same eigenvalues are similar:** having the same eigenvalues is not sufficient to conclude similarity.
- **Assuming every matrix is diagonalizable:** enough linearly independent eigenvectors are required.
- **Applying similarity invariants to matrices changed by independent domain and codomain bases:** invariants such as trace and determinant are tied to similarity of an operator on the same space, not automatically preserved under arbitrary two-sided equivalence.
- **Forgetting the column-vector convention:** formulas in this lesson use column coordinates and left matrix multiplication.

## 14. Self-check exercises

**Exercise 1 – Coordinates.** In `ℝ²`, given `B=((1,1),(1,-1))` and `v=(4,2)`. Find `[v]_B` by solving a linear system.

**Exercise 2 – Transition matrix.** With basis B from Exercise 1 and standard basis E, form `P_{E←B}`, compute its inverse, and verify the coordinate result.

**Exercise 3 – Changing basis of a map.** Given `T(x,y)=(x+y,2y)`, with standard matrix `A=[[1,1],[0,2]]`. Switch to basis B=`((1,0),(1,1))` for both domain and codomain. Compute `P⁻¹AP`.

**Exercise 4 – Direct verification.** For Exercise 3, compute `T(b₁)` and `T(b₂)`, express each image in B, and verify that the two coordinate vectors form the columns of the new matrix.

**Exercise 5 – Two different bases.** Given the map `T(x,y)=(x+y,2y)`, domain basis `B=((1,1),(1,0))`, and codomain basis `C=((1,0),(1,1))`. Form `P_V`, `P_W`, and compute `[T]_{C←B}`.

**Exercise 6 – Invariants.** Prove that the determinant and trace of two similar matrices are equal. Why does this conclusion not automatically apply to matrices transformed by two different transition matrices on the two sides?

**Exercise 7 – Diagonalization.** Given the matrix `A=[[1,1],[0,2]]`. Find its eigenvalues and linearly independent eigenvectors, form P, and verify that `P⁻¹AP` is a diagonal matrix.

**Exercise 8 – Identifying a misconception.** Someone forms matrix P by placing the coordinates of the old basis vectors in the new basis as columns, then uses `P⁻¹AP`. Explain which direction they reversed and how to fix it.

**Exercise 9 – General formula.** Let A be an m×n matrix, `P_V` be n×n, and `P_W` be m×m. Check the dimensions of the product `P_W⁻¹ A P_V` and explain why the new matrix still has dimensions m×n.

**Comprehensive exercise:** A linear system receives inputs in `ℝ³` and returns outputs in `ℝ²`. Its matrix in the standard bases is:

\[
A=\begin{bmatrix}1&1&0\\0&1&1\end{bmatrix}.
\]

Choose a new basis for the domain:

\[
B=((1,0,0),(1,1,0),(0,1,1)),
\]

and a new basis for the codomain:

\[
C=((1,0),(1,1)).
\]

(a) Form `P_V` and `P_W`; (b) verify that both matrices are invertible; (c) compute `A_new=P_W⁻¹AP_V`; (d) check each column by applying the map to the new basis vectors; (e) explain why the result is a representation matrix of the same map, even though the entries have changed.

Changing basis alters the coordinates of vectors and the representation matrix of a transformation, but does not alter the linear map itself. A transition matrix is formed from the coordinates of the new basis vectors in the old basis. For a map between two spaces, the general formula is `P_W⁻¹A_oldP_V`; for an operator on the same space using the same basis on both sides, we obtain the similarity transformation `P⁻¹AP`. Clearly distinguishing the two transition matrices and the direction of coordinate conversion is the key to avoiding reversed multiplication order.

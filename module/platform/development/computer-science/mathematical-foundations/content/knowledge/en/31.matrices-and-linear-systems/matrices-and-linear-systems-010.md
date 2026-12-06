# Determinants and volume scaling

A square matrix describes how vectors in space are transformed. When applying a matrix to a square, a parallelepiped, or an arbitrary region, the size of the shape can increase, decrease, or be squashed into a lower dimension. The **determinant** of a matrix gives the exact signed volume scaling factor; the absolute value of the determinant is the scaling factor for area, volume, or hypervolume.

This geometric meaning helps us understand why a determinant equal to 0 corresponds to a transformation that loses dimension, why a negative determinant indicates orientation reversal, and why a determinant with absolute value 1 preserves volume. These results connect directly to matrix invertibility, systems of linear equations, computer graphics, and coordinate transformations. This lesson belongs to the **Matrices and Linear Systems** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where linear algebra is used to model transformations and reason about spatial structure.

## 1. What does the determinant measure?

For an `n×n` square matrix `A`, the determinant is denoted `det(A)` or `|A|`. Geometrically:

- `|det(A)|` is the factor by which the transformation `x↦Ax` multiplies area in `R²`, volume in `R³`, or `n`-dimensional hypervolume in `Rⁿ`.
- The sign of `det(A)` indicates whether the transformation preserves or reverses orientation.
- If `det(A)=0`, the transformation squashes the space into a lower dimension and makes the `n`-dimensional volume equal to 0.

Therefore, the determinant can take negative values, even though ordinary area and volume are nonnegative. The signed value is the **oriented volume**; when geometric magnitude is needed, we use the absolute value.

For a measurable region `S⊆Rⁿ` with finite `n`-dimensional volume and linear transformation `T(x)=Ax`, the formula is:

\[
\boxed{\operatorname{Vol}_n(A(S))
=|\det(A)|\operatorname{Vol}_n(S).}
\]

Here `Volₙ` is `n`-dimensional volume (Lebesgue measure). If `det(A)≠0`, the formula also holds for regions with infinite volume in the measure sense. If `det(A)=0`, the image of the region lies in a subspace of dimension smaller than `n`, so its `n`-dimensional volume equals 0; in that case the formula above is understood directly for regions of finite volume.

## 2. Two-dimensional case: area of a parallelogram

Consider two vectors in the plane:

\[
u=\begin{pmatrix}a\\c\end{pmatrix},
\qquad
v=\begin{pmatrix}b\\d\end{pmatrix}.
\]

Place them as the two columns of a matrix:

\[
A=\begin{pmatrix}a&b\\c&d\end{pmatrix}.
\]

The two vectors `u` and `v` form two adjacent sides of a parallelogram. The area of the parallelogram equals:

\[
\boxed{\operatorname{Area}=|ad-bc|=|\det(A)|.}
\]

The two-dimensional determinant is:

\[
\boxed{\det\begin{pmatrix}a&b\\c&d\end{pmatrix}=ad-bc.}
\]

If `det(A)>0`, the order of the two vectors creates positive orientation according to the plane convention; if `det(A)<0`, that order is reversed; if the determinant equals 0, the two vectors are collinear and the parallelogram is squashed into a line segment or a point.

### Example

Given:

\[
u=\begin{pmatrix}3\\1\end{pmatrix},
\qquad
v=\begin{pmatrix}1\\2\end{pmatrix}.
\]

The matrix whose two columns are `u,v`:

\[
A=\begin{pmatrix}3&1\\1&2\end{pmatrix}.
\]

We compute:

\[
\det(A)=3\cdot2-1\cdot1=5.
\]

Thus the parallelogram formed by the two vectors has an area of 5 square units. The determinant is positive, so the order `(u,v)` preserves standard orientation.

## 3. The determinant is oriented area

Consider the unit square whose two sides are the basis vectors:

\[
e_1=\begin{pmatrix}1\\0\end{pmatrix},
\qquad
e_2=\begin{pmatrix}0\\1\end{pmatrix}.
\]

The matrix `A` maps these two sides to its two columns:

\[
Ae_1=u,\qquad Ae_2=v.
\]

Therefore the image of the unit square is the parallelogram with sides `u,v`. The area of the original square equals 1, so the area of the image is precisely `|det(A)|`.

The sign of the determinant records the oriented order of the two sides:

- Positive: the order of the two sides is compatible with standard orientation.
- Negative: the order of the two sides is reversed.
- Equal to 0: the two sides are linearly dependent, leaving no two-dimensional region with positive area.

This is why the determinant is often called oriented area in two dimensions.

## 4. Three-dimensional case: volume of a parallelepiped

In `R³`, three linearly independent vectors `u,v,w` form three adjacent edges of a parallelepiped. Place them as the columns of a matrix:

\[
A=\begin{pmatrix}|&|&|\\u&v&w\\|&|&|\end{pmatrix}.
\]

The volume of the parallelepiped is:

\[
\boxed{\operatorname{Vol}=|\det(A)|.}
\]

The determinant can be written as a scalar triple product:

\[
\boxed{\det(A)=u\cdot(v\times w).}
\]

The cross product `v×w` is perpendicular to the base and has magnitude equal to the base area. The dot product with `u` takes the signed height component. Therefore the absolute value of the scalar triple product equals base area times height.

### Example

Consider three vectors:

\[
u=\begin{pmatrix}1\\0\\1\end{pmatrix},\quad
v=\begin{pmatrix}2\\1\\0\end{pmatrix},\quad
w=\begin{pmatrix}0\\1\\2\end{pmatrix}.
\]

Matrix:

\[
A=\begin{pmatrix}
1&2&0\\
0&1&1\\
1&0&2
\end{pmatrix}.
\]

Expand along the first row:

\[
\begin{aligned}
\det(A)
&=1\begin{vmatrix}1&1\\0&2\end{vmatrix}
-2\begin{vmatrix}0&1\\1&2\end{vmatrix}\\
&=1(2)-2(0-1)\\
&=4.
\end{aligned}
\]

The volume of the parallelepiped equals `|4|=4` cubic units; the positive sign indicates that the tuple of vectors preserves standard orientation.

## 5. The n-dimensional case: hypervolume

In `Rⁿ`, `n` vectors forming the columns of a square matrix create an `n`-dimensional parallelepiped. The determinant has absolute value equal to the hypervolume of that shape:

\[
\boxed{\operatorname{Vol}_n
(v_1,\ldots,v_n)=
\left|\det\begin{pmatrix}|&&|\\v_1&\cdots&v_n\\|&&|\end{pmatrix}\right|.}
\]

For `n=2`, this is area; for `n=3`, this is ordinary volume; for `n=4`, it is four-dimensional volume, commonly called hypervolume.

We do not need to directly visualize high-dimensional spaces to use the formula. The algebra of determinants provides the computation and required properties.

## 6. Volume scaling factor of a linear transformation

Given a square matrix `A` and the transformation `T(x)=Ax`. For every measurable region `S` with finite `n`-dimensional volume:

\[
\boxed{\operatorname{Vol}_n(T(S))
=|\det(A)|\operatorname{Vol}_n(S).}
\]

Examples:

- If `|det(A)|=3`, every region with finite volume is transformed into a region with 3 times the volume.
- If `|det(A)|=0.2`, the image volume equals 20% of the original volume.
- If `det(A)=0`, the image is squashed into a lower-dimensional space and the full `n`-dimensional volume equals 0.
- If `|det(A)|=1`, volume is preserved, even though shape and lengths may change.

This is a universal factor for every region `S`; it does not depend on the specific shape of the region.

### Affine maps with added translation

If:

\[
T(x)=Ax+b,
\]

then translation by `b` does not change volume. Therefore:

\[
\operatorname{Vol}_n(T(S))
=|\det(A)|\operatorname{Vol}_n(S).
\]

The `A` part determines scaling and orientation reversal; the `b` part only shifts position.

## 7. Meaning of the determinant sign: preserving vs. reversing orientation

In the plane, positive orientation can be pictured as counterclockwise from the first vector to the second vector. In three-dimensional space, orientation is determined by the right-hand rule. More generally, the sign of the determinant depends on the ordering of an oriented basis.

For invertible transformations:

- `det(A)>0`: the transformation preserves orientation.
- `det(A)<0`: the transformation reverses orientation.
- `det(A)=0`: the transformation is singular, lacking a full orientation in `n` dimensions due to loss of dimension.

Swapping two columns of a matrix flips the sign of the determinant. The parallelogram or parallelepiped still has the same magnitude, yet the oriented order of its edges is reversed.

### Example of reflection across the vertical axis

The reflection in the plane:

\[
T(x,y)=(-x,y)
\]

has matrix:

\[
A=\begin{pmatrix}-1&0\\0&1\end{pmatrix},
\qquad \det(A)=-1.
\]

Area is preserved because `|det(A)|=1`, but orientation is reversed because the determinant is negative.

## 8. Zero determinant and dimension collapse

If `det(A)=0`, the columns of `A` are linearly dependent. Then there exists a nontrivial linear combination of the columns equal to the zero vector. The parallelepiped formed by the columns is squashed into a space of dimension smaller than `n`.

Example in two dimensions:

\[
A=\begin{pmatrix}1&2\\2&4\end{pmatrix}.
\]

The two columns `(1,2)` and `(2,4)` are collinear, so:

\[
\det(A)=1\cdot4-2\cdot2=0.
\]

The image of the unit square is just a line segment lying on the line `y=2x`, so the two-dimensional area equals 0.

In three dimensions, if three columns are coplanar, the parallelepiped is squashed into a plane or a line and the three-dimensional volume equals 0.

A zero determinant is also equivalent to a non-invertible matrix. The transformation has lost at least one direction, so not every input can be uniquely recovered from the output.

## 9. Basic transformations and volume factors

Many familiar transformations have easy-to-compute determinants. They help us predict the effect on area or volume.

### Scaling along each axis

In two dimensions:

\[
A=\begin{pmatrix}s_x&0\\0&s_y\end{pmatrix},
\qquad \det(A)=s_xs_y.
\]

The area factor is `|sₓsᵧ|`. In three dimensions, a diagonal matrix has determinant equal to the product of the three scaling factors.

For example `A=diag(2,3)` multiplies the horizontal dimension by 2 and the vertical dimension by 3; area is multiplied by 6.

### Rotation

Rotation matrix by angle `θ`:

\[
Q=\begin{pmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{pmatrix}.
\]

Determinant:

\[
\det(Q)=\cos^2\theta+\sin^2\theta=1.
\]

Rotation preserves orientation and preserves area. It also preserves lengths and angles because the matrix is orthogonal.

### Reflection

Reflection across the vertical axis has determinant `-1`; reflection across a line through the origin in the plane also has determinant `-1`. Area is unchanged, orientation is reversed.

### Shear

Consider:

\[
A=\begin{pmatrix}1&k\\0&1\end{pmatrix}.
\]

We have `det(A)=1`. Shear slants shapes while preserving area. It does not necessarily preserve lengths or angles.

### Projection

Projection from `R³` onto the `xy`-plane can be represented by:

\[
A=\begin{pmatrix}1&0&0\\0&1&0\\0&0&0\end{pmatrix}.
\]

The determinant equals 0. The `z`-axis dimension is removed, so the three-dimensional volume of the image equals 0.

## 10. Important algebraic properties of determinants

Geometric meaning is reflected through the following algebraic rules.

### Identity matrix and transpose matrix

\[
\det(I_n)=1,
\qquad
\boxed{\det(A^T)=\det(A).}
\]

Transposition swaps rows into columns without changing the determinant.

### Matrix product

For two square matrices of the same dimensions:

\[
\boxed{\det(AB)=\det(A)\det(B).}
\]

Geometrically: transforming by `B` first multiplies volume by `|det(B)|`; then transforming by `A` multiplies volume by `|det(A)|`. The total factor is the product of the two factors.

### Inverse matrix

If `A` is invertible:

\[
\boxed{\det(A^{-1})=\frac1{\det(A)}.}
\]

The inverse transformation must restore the original volume, so the volume factor is the reciprocal.

### Multiplying a matrix by a scalar

For an `n×n` matrix:

\[
\boxed{\det(cA)=c^n\det(A).}
\]

Each dimension is multiplied by `c`, so the oriented hypervolume is multiplied by `cⁿ`. Note that the exponent is the matrix size, not just `c`.

### Triangular matrices

If `A` is an upper triangular or lower triangular matrix, the determinant equals the product of the elements on the main diagonal:

\[
\boxed{\det(A)=\prod_{i=1}^{n}a_{ii}.}
\]

This is very useful after Gaussian elimination.

## 11. Effect of row operations

When computing the determinant using elementary row operations:

| Row operation | Effect on determinant |
|---|---|
| Swap two rows | Reverses the sign of the determinant |
| Multiply a row by `c` | Determinant multiplied by `c` |
| Add `c` times a row to another row | Determinant unchanged |

Therefore, when using Gaussian elimination to reduce a matrix to triangular form, it is necessary to track row swaps and row scalings to adjust the final determinant.

For example, if after Gaussian elimination we obtain an upper triangular matrix `U` by swapping rows once and without scaling rows, then:

\[
\det(A)=-\det(U)
=-\prod_i u_{ii}.
\]

If a row was multiplied by `c`, we must divide back by `c` when recovering the original determinant (with `c≠0`).

## 12. Cofactor expansion of the determinant

For a matrix `A=(aᵢⱼ)`, the cofactor at position `(i,j)` is:

\[
C_{ij}=(-1)^{i+j}M_{ij},
\]

where `Mᵢⱼ` is the minor determinant obtained by deleting row `i` and column `j`.

Expansion along row `i`:

\[
\boxed{\det(A)=\sum_{j=1}^{n}a_{ij}C_{ij}.}
\]

Expansion along column `j`:

\[
\boxed{\det(A)=\sum_{i=1}^{n}a_{ij}C_{ij}.}
\]

We usually choose a row or column with many zeros to reduce the number of computations.

For a `3×3` matrix:

\[
A=\begin{pmatrix}
a&b&c\\d&e&f\\g&h&i
\end{pmatrix},
\]

we have:

\[
\det(A)=a(ei-fh)-b(di-fg)+c(dh-eg).
\]

The signs along the first row are `+,-,+` respectively.

## 13. Determinants and matrix invertibility

For an `n×n` square matrix `A`, the following statements are equivalent:

- `det(A)≠0`.
- `A` is invertible.
- The columns of `A` are linearly independent.
- The rows of `A` are linearly independent.
- `rank(A)=n`.
- The homogeneous system `Ax=0` has only the solution `x=0`.
- The map `x↦Ax` is bijective on `Rⁿ`.

If `det(A)=0`, the matrix is singular, the columns are linearly dependent, and the kernel contains a nonzero vector.

### Connection to systems of linear equations

For a square system:

\[
Ax=b,
\]

if `det(A)≠0`, the system has a unique solution for every `b`, specifically `x=A⁻¹b`. If `det(A)=0`, one cannot conclude that the system always has no solution; depending on `b`, the system may have no solution or infinitely many solutions. A zero determinant only indicates that there is no unique solution for all right-hand sides.

## 14. Example: determinant and solution of a system of equations

Consider:

\[
\begin{cases}
2x+y=5,\\
x+3y=7.
\end{cases}
\]

Coefficient matrix:

\[
A=\begin{pmatrix}2&1\\1&3\end{pmatrix}.
\]

Determinant:

\[
\det(A)=2\cdot3-1\cdot1=5\ne0.
\]

Since the determinant is nonzero, the system has a unique solution. Solving the system:

\[
2x+y=5,\qquad x+3y=7
\]

gives `x=8/5`, `y=9/5`. The transformation matrix does not lose dimension, so each output corresponds to exactly one input.

## 15. Why is the determinant of a composition a product?

Suppose `B` transforms a region first, and then `A` transforms the result. The composition has matrix `AB`:

\[
x\xrightarrow{B}Bx\xrightarrow{A}A(Bx)=ABx.
\]

Volume after the first step:

\[
V_1=|\det(B)|V_0.
\]

After the second step:

\[
V_2=|\det(A)|V_1
=|\det(A)||\det(B)|V_0.
\]

Since `V₂=|det(AB)|V₀`, we have:

\[
|\det(AB)|=|\det(A)\det(B)|.
\]

The full algebraic property preserves sign as well:

\[
\det(AB)=\det(A)\det(B).
\]

The sign indicates the total parity of orientation reversals of the two composed transformations.

## 16. What does a determinant equal to 1 mean?

If `det(A)=1`, the transformation preserves oriented volume and preserves orientation. However, it does **not necessarily** preserve lengths, angles, or shapes.

Example of a shear:

\[
A=\begin{pmatrix}1&2\\0&1\end{pmatrix},
\qquad \det(A)=1.
\]

The unit square is transformed into a slanted parallelogram with the same area 1. The side lengths and angles have changed.

If `det(A)=-1`, the transformation preserves volume magnitude but reverses orientation. If `|det(A)|=1`, volume is preserved in both cases.

To preserve all lengths and angles under the Euclidean inner product, a stronger condition is needed:

\[
\boxed{A^TA=I.}
\]

This is the condition for an orthogonal matrix. An orthogonal matrix has determinant `+1` or `-1`.

## 17. Determinants and eigenvalues

If a square matrix `A` has eigenvalues `λ₁,...,λₙ` counted over the complex numbers with algebraic multiplicity, then:

\[
\boxed{\det(A)=\prod_{i=1}^{n}\lambda_i.}
\]

In particular, `det(A)=0` if and only if at least one eigenvalue equals 0. An eigendirection corresponding to eigenvalue 0 is mapped to the zero vector.

For a diagonal matrix `diag(λ₁,...,λₙ)`, this formula follows immediately from independent scaling along each axis: oriented volume is multiplied by the product of the factors.

## 18. How to compute determinants in practice

For small matrices, cofactor expansion can be convenient. For large matrices, Gaussian elimination is usually more efficient.

Procedure using Gaussian elimination:

1. Use adding a multiple of one row to another to create zeros below the diagonal; this manipulation does not change the determinant.
2. Each time two rows are swapped, record a sign flip.
3. If a row is multiplied by a factor, record that factor to adjust the result.
4. Once the matrix becomes triangular, multiply the diagonal elements.
5. Adjust according to the operations performed to recover the original `det(A)`.

In numerical computation with large matrices, numerical libraries usually use LU decomposition with pivoting instead of direct determinant expansion. One should distinguish computing determinants for mathematical analysis from numerically stable linear system solving; if the goal is solely to solve `Ax=b`, one should usually use a linear solver instead of computing `A⁻¹` or the determinant explicitly.

## 19. Applications in computer science

### Computer graphics and geometry

Determinants indicate how much a matrix transformation increases or decreases the area or volume of an object. The sign of the determinant helps detect reflections that flip face orientation and can affect vertex winding order, normals, or backface culling rules.

### Coordinate changes and modeling

When changing coordinate systems, the determinant of the transformation matrix gives the volume scaling factor between the two systems. In multivariable integration, the Jacobian determinant plays a role analogous to `|det(A)|` for a linear transformation.

### Image processing and spatial data

A linear transformation with a small determinant shrinks region areas; a zero determinant indicates that data has been squashed onto a line or plane, losing geometric information.

### Linear system analysis

A nonzero determinant guarantees that the coefficient matrix is invertible and the square system has a unique solution for every right-hand side. A zero determinant signals that the equations or linear constraints are dependent in some way.

## 20. Python code for computing and checking determinants

For small matrices, NumPy can be used to compute the determinant and check the area or volume factor:

```python
import numpy as np

A = np.array([
    [3.0, 1.0],
    [1.0, 2.0],
])

det_a = np.linalg.det(A)
area_scale = abs(det_a)

print(det_a)       # 5.0
print(area_scale)  # 5.0
```

To check via a parallelogram, the two columns of `A` are the two edge vectors. The area of the image of the unit square equals `abs(det_a)`.

### Checking volume in three dimensions

```python
import numpy as np

A = np.array([
    [1.0, 2.0, 0.0],
    [0.0, 1.0, 1.0],
    [1.0, 0.0, 2.0],
])

signed_volume = np.linalg.det(A)
volume_scale = abs(signed_volume)

print(signed_volume)  # 4.0
print(volume_scale)   # 4.0
```

Floating-point values can contain rounding errors. For matrices whose determinant is very close to 0, one should not conclude singularity solely by exact floating-point equality comparison with 0; tolerances and the conditioning of the problem must be considered.

## 21. Common mistakes

**Using the determinant in place of area while forgetting the absolute value.** The determinant is signed; geometric area and volume are nonnegative, so use `|det(A)|`.

**Thinking a negative determinant means negative volume.** Volume magnitude remains positive; the sign only records orientation.

**Assuming a determinant equal to 1 preserves all lengths.** A determinant equal to 1 only preserves oriented volume. Shear is a counterexample; preserving Euclidean inner products requires `AᵀA=I`.

**Assuming a determinant equal to 0 means the image is the zero vector.** The image can be a line or a plane; what is certain is that it has dimension less than `n` and `n`-dimensional volume equal to 0.

**Confusing the product of column lengths with the determinant.** The volume formula uses the scalar triple product, not just the product of column lengths. Only when the columns are orthogonal does the determinant magnitude equal the product of column lengths.

**Forgetting to track row swaps during Gaussian elimination.** Swapping two rows flips the sign of the determinant; scaling a row multiplies the determinant by the same factor; adding a multiple of a row leaves the determinant unchanged.

**Confusing `det(cA)` with `c det(A)`.** For an `n×n` matrix, the correct formula is `det(cA)=cⁿdet(A)`.

**Assuming `det(A)=0` makes every system `Ax=b` have no solution.** The system can have no solution or infinitely many solutions depending on the right-hand side; what is lost is uniqueness for every `b`.

**Using determinants to numerically solve every linear system.** For large or ill-conditioned matrices, use a system-solving algorithm based on an appropriate factorization instead of computing the determinant and explicit inverse.

## 22. Workflow for analyzing the geometric meaning of determinants

1. **Identify matrix dimensions:** an `n×n` square matrix describes a map from `Rⁿ` to `Rⁿ`.
2. **Identify the shape under consideration:** the unit square, the parallelepiped formed by the columns, or a region `S`.
3. **Compute the determinant:** use direct formulas, expansion, or Gaussian elimination while tracking row operations.
4. **Take the absolute value:** `|det(A)|` is the area/volume factor.
5. **Examine the sign:** positive preserves orientation, negative reverses orientation.
6. **Check the zero case:** if the determinant equals 0, the image loses dimension and full volume equals 0.
7. **Relate to invertibility:** a nonzero determinant is equivalent to a bijective map in finite-dimensional spaces of equal dimension.
8. **Check desired properties:** preserving volume requires `|det(A)|=1`; preserving inner products requires `AᵀA=I`.
9. **Interpret by application:** clearly state which geometric quantity is scaled by what factor and whether orientation is reversed.

## 23. Self-check

1. Compute the determinant of `A=[[2,1],[3,4]]` and state the area scaling factor.
2. By what factor does the matrix `diag(2,3)` change area in the plane?
3. If `det(A)=-5`, by what factor does volume change and does orientation change?
4. Why do two linearly dependent vectors form a parallelogram of area 0?
5. Compute the determinant of the matrix `[[1,2,0],[0,1,1],[1,0,2]]`.
6. If `det(A)=0`, is the matrix invertible? Must the image necessarily be only the zero vector?
7. State the determinant formula for the product of two matrices.
8. For an `n×n` matrix, what does `det(cA)` equal?
9. How do the three elementary row operations affect the determinant?
10. Why does the shear matrix `[[1,k],[0,1]]` preserve area without necessarily preserving angles?
11. What condition ensures a square matrix preserves the Euclidean inner product?
12. If `det(A)≠0`, how many solutions does the square system `Ax=b` have for every `b`?
13. If `T(x)=Ax+b`, does the translation part `b` affect the volume scaling factor?

**Suggested answers:**

1. `det(A)=2·4-1·3=5`; the area factor is 5.
2. Multiplies by `|2·3|=6` times.
3. Volume is multiplied by 5; orientation is reversed because the determinant is negative.
4. The two vectors are collinear, so the shape is squashed into a line segment and has no two-dimensional area.
5. `det(A)=4`.
6. Not invertible. The image can be a line or a plane; its dimension merely needs to be smaller than the domain dimension.
7. `det(AB)=det(A)det(B)`.
8. `det(cA)=cⁿdet(A)`.
9. Swapping two rows: flips sign; multiplying a row by `c`: multiplies determinant by `c`; adding a multiple of one row to another: unchanged.
10. The determinant equals 1 so area stays unchanged; shear alters angles between vectors.
11. `AᵀA=I`.
12. Exactly one solution.
13. No. Translation does not change volume; the factor remains `|det(A)|`.

## Conclusion

The determinant of a square matrix is the oriented volume of the parallelepiped formed by its columns, and its absolute value is the scaling factor for area, volume, or hypervolume of the linear transformation. A positive sign indicates preserving orientation, a negative sign indicates reversing orientation; a determinant equal to 0 indicates that the transformation loses dimension. The properties `det(AB)=det(A)det(B)`, `det(Aᵀ)=det(A)`, and `det(cA)=cⁿdet(A)` directly reflect how volume changes across successive transformations. A nonzero determinant is equivalent to invertibility and guarantees that a square system has a unique solution for every right-hand side. Volume preservation (`|det(A)|=1`) must be distinguished from length and angle preservation (`AᵀA=I`); these two requirements are not the same. Understanding the geometric meaning of determinants connects matrix computation with geometry, linear systems, and computer science applications.

# Linear combinations and span

In the **Computer Science Mathematical Foundations** module, vectors and vector spaces provide a way to represent data, states, signals, and linear transformations. Two foundational concepts are **linear combination** and **span**. A linear combination specifies how to combine a set of vectors using scalar coefficients; the span consists of all vectors that can be generated in this way. This concept connects directly to systems of linear equations, column spaces, matrix rank, and determining whether a set of vectors is sufficient to represent every element of a space.

## 1. Vector spaces and coefficients

To talk about linear combinations, we first need a vector space `V` over a field of scalars `F`. In basic examples, `F` is usually `ℝ` or `ℂ`.

A vector space has two operations:

- Vector addition: for `u,v∈V`, the sum `u+v` also belongs to `V`.
- Scalar multiplication: for `a∈F` and `v∈V`, the product `av` also belongs to `V`.

The operations must satisfy axioms such as associativity and commutativity of addition, existence of the zero vector and additive inverses, and distributive rules. Thanks to these axioms, we can add multiple vectors and multiply them by coefficients in a consistent way.

Examples of vector spaces:

- `ℝ²`, `ℝ³`, and more generally `ℝⁿ` with component-wise operations.
- The set of real polynomials of degree at most `d`.
- The set of `m×n` matrices over `ℝ`.
- The set of functions from a domain to `ℝ`, if addition and scalar multiplication are defined pointwise.

The field of scalars is part of the model. When saying a set of vectors spans a space, the coefficients are allowed to be taken from the chosen field.

## 2. Linear combinations

Given vectors `v₁,v₂,...,vₖ` in a vector space `V` over a field `F`. A **linear combination** of them is a vector of the form:

```text
u = a₁v₁ + a₂v₂ + ... + aₖvₖ
```

where `a₁,...,aₖ∈F` are scalar coefficients.

Each coefficient indicates how much the corresponding vector contributes to the result. Coefficients can be positive, negative, or `0`; thus linear combinations allow adding, subtracting, and scaling vectors.

### 2.1. Example in ℝ²

Given:

```text
v₁ = (1, 2)
v₂ = (2, 1)
```

The vector `u=(4,5)` is a linear combination of `v₁,v₂` because:

```text
u = 2v₁ + 1v₂
  = 2(1,2) + (2,1)
  = (2,4) + (2,1)
  = (4,5)
```

Conversely, to check whether a vector is a linear combination of given vectors, we set up unknown coefficients and solve a system of equations.

### 2.2. Non-representable example

Given `v₁=(1,2)` and `v₂=(2,4)`. Every linear combination has the form:

```text
a(1,2) + b(2,4)
= (a+2b, 2a+4b)
= (t, 2t)
```

with `t=a+2b`. Therefore every generated vector has its second coordinate equal to twice its first coordinate. The vector `(3,5)` cannot have the form `(t,2t)`, so it is not a linear combination of `v₁,v₂`.

Meanwhile `(3,6)` can be represented, for example:

```text
(3,6) = 3(1,2) + 0(2,4)
```

## 3. Span

For a set of vectors `S={v₁,...,vₖ}`, the **span** of `S`, denoted `span(S)` or `⟨S⟩`, is the set of all linear combinations of the vectors in `S`:

```text
span(v₁,...,vₖ)
= {a₁v₁ + ... + aₖvₖ | a₁,...,aₖ∈F}
```

Hence, a vector `u` belongs to the span if and only if there exist coefficients `a₁,...,aₖ` such that:

```text
u = a₁v₁ + ... + aₖvₖ
```

If `u∈span(S)`, we say `u` is spanned by `S`, or `S` can represent `u`.

For an infinite set `S`, each linear combination still uses only finitely many vectors of `S`. The span does not automatically include infinite sums; considering infinite sums requires additional structure such as a norm, distance, and convergence conditions.

## 4. Why is the span a subspace?

For any set of vectors `S⊆V`, `span(S)` is a subspace of `V`.

We verify the three conditions:

1. **Contains the zero vector:** choosing all coefficients equal to `0` yields the zero vector. Thus `0∈span(S)`.
2. **Closed under addition:** if `u=Σᵢaᵢvᵢ` and `w=Σᵢbᵢvᵢ`, then:

```text
u+w = Σᵢ(aᵢ+bᵢ)vᵢ
```

This is still a linear combination of the vectors in `S`.

3. **Closed under scalar multiplication:** for `c∈F`:

```text
cu = cΣᵢaᵢvᵢ = Σᵢ(caᵢ)vᵢ
```

This is also a linear combination of `S`.

Therefore `span(S)` is a subspace. It is the smallest subspace containing every vector in `S`: any subspace containing `S` must contain all linear combinations of `S`.

## 5. Geometry of the span

In `ℝ²` and `ℝ³`, the span can be visualized geometrically:

| Spanning set | Typical span |
|---|---|
| No vectors | `{0}` |
| One nonzero vector in `ℝ²` | A line through the origin |
| Two non-collinear vectors in `ℝ²` | The entire plane `ℝ²` |
| Two non-collinear vectors in `ℝ³` | A plane through the origin |
| Three linearly independent vectors in `ℝ³` | All of `ℝ³` |

The span always passes through the origin because it always contains the zero vector. A line or plane not passing through the origin is typically an affine space, not a linear subspace.

### 5.1. Spanning a line

Given `v=(2,-1,3)∈ℝ³`. Then:

```text
span(v) = {t(2,-1,3) | t∈ℝ}
```

This is the line through the origin with direction `v`. Every vector on the line has the form `(2t,-t,3t)`.

### 5.2. Spanning a plane in ℝ³

Given:

```text
u = (1,0,1)
v = (0,1,1)
```

Every linear combination has the form:

```text
au+bv = (a,b,a+b)
```

Hence:

```text
span(u,v) = {(x,y,z)∈ℝ³ | z=x+y}
```

This is the plane through the origin with equation `z=x+y`.

## 6. Span example in polynomials

Consider the space `P₂` consisting of real polynomials of degree at most `2`. The set:

```text
S = {1, x, x²}
```

spans all of `P₂`, since every polynomial `p(x)=a+bx+cx²` can be written as:

```text
p(x) = a·1 + b·x + c·x²
```

Example:

```text
2 - 3x + 5x² = 2·1 - 3·x + 5·x²
```

Thus `span(1,x,x²)=P₂`. This example shows that span applies not only to geometric vectors; polynomials are also elements of a vector space.

## 7. Checking whether a vector belongs to a span

Given vectors `v₁,...,vₖ` and a target vector `b`. We need to solve:

```text
a₁v₁ + ... + aₖvₖ = b
```

Place the vectors `vᵢ` as the columns of a matrix `A`:

```text
A = [v₁ v₂ ... vₖ]
a = (a₁,...,aₖ)ᵀ
```

Then the condition becomes a system of linear equations:

```text
Aa = b
```

Therefore:

- `b∈span(v₁,...,vₖ)` if and only if the system `Aa=b` has at least one solution.
- If the system has no solution, `b` does not belong to the span.
- If the system has multiple solutions, there can be multiple ways to represent the same vector.

### 7.1. System solving example

Given two columns:

```text
v₁ = (1,2)
v₂ = (2,1)
b  = (4,5)
```

We need to find `a₁,a₂` such that:

```text
a₁ + 2a₂ = 4
2a₁ + a₂ = 5
```

Solving the system yields `a₁=2`, `a₂=1`, so:

```text
b = 2v₁ + v₂
```

The two vectors `v₁,v₂` are not collinear, so they span all of `ℝ²`; hence every vector in `ℝ²` can be represented in terms of them.

## 8. Matrices, column space, and rank

For a matrix `A∈F^{m×n}`, let its columns be `a₁,...,aₙ`. The **column space** of `A` is:

```text
Col(A) = span(a₁,...,aₙ)
```

This is the set of all vectors of the form `Ax`, with `x∈Fⁿ`:

```text
Col(A) = {Ax | x∈Fⁿ}
```

The system `Ax=b` has a solution if and only if `b∈Col(A)`. Thus the column space describes precisely every right-hand side for which the system of equations can be solved.

The **column rank** of a matrix is the dimension of the column space:

```text
rank(A) = dim(Col(A))
```

The rank tells us the maximum number of independent directions formed by the columns. It does not necessarily equal the number of columns, because some columns may be linear combinations of the remaining columns.

### 8.1. Example of a matrix with dependent columns

Consider:

```text
A = [1  2]
    [2  4]
```

The second column is twice the first column. Therefore:

```text
Col(A) = span((1,2))
rank(A) = 1
```

The system `Ax=b` has a solution only if `b` lies on the line `y=2x`. For instance, `(3,6)` belongs to the column space, whereas `(3,5)` does not.

## 9. Spanning sets can be redundant

A spanning set does not need to be linearly independent. A set may contain redundant vectors and still span the same space.

Example in `ℝ²`:

```text
v₁ = (1,0)
v₂ = (0,1)
v₃ = (1,1) = v₁+v₂
```

All three vectors span `ℝ²`, but `v₃` adds no new direction. We can drop `v₃` without changing the span:

```text
span(v₁,v₂,v₃) = span(v₁,v₂) = ℝ²
```

Conversely, if we drop `v₁` or `v₂`, the remaining two vectors span only a line. Redundant vectors can be removed to obtain a more compact spanning set.

## 10. Spanning sets and linear independence

Vectors `v₁,...,vₖ` are **linearly independent** if the equation:

```text
a₁v₁ + ... + aₖvₖ = 0
```

has only the solution:

```text
a₁ = a₂ = ... = aₖ = 0
```

If there exists a solution with at least one nonzero coefficient, the vectors are linearly dependent. In that case at least one vector can be expressed as a linear combination of the remaining vectors.

In a finite-dimensional space, a minimal spanning set (no vector can be removed while still spanning the same space) is a basis. A basis both spans the entire space and is linearly independent.

For example, `((1,0),(0,1))` is the standard basis of `ℝ²`. The two vectors span the entire plane and neither vector is a multiple of the other.

## 11. Relationship between number of spanning vectors and dimension

Suppose `V` has finite dimension `n`.

- Every set of more than `n` vectors in `V` is linearly dependent.
- A set of fewer than `n` vectors cannot span all of `V`.
- A set of exactly `n` vectors spans `V` if and only if it is linearly independent.

Therefore, in `ℝⁿ`, at least `n` vectors are required to span the entire space. If there are exactly `n` vectors and they are linearly independent, they form a basis.

One must not conclude that a set of `n` vectors definitely spans `ℝⁿ`; one must check linear independence or the rank of the column matrix.

## 12. Span depends on the scalar field

The span is determined not only by the vectors but also by the field of scalars.

For example, consider the vectors `(1,0)` and `(0,1)` in `ℝ²`:

- If coefficients are taken from `ℝ`, they span all of `ℝ²`.
- If coefficients are taken only from `ℚ`, the combinations have rational coordinates; the span is `ℚ²`, not all of `ℝ²`.

Therefore, when stating `span(S)`, one must clearly understand the vector space under consideration and the scalar field. In standard geometry problems, the field is usually `ℝ`; in some algebraic or coding applications, finite fields may also be used.

## 13. Applications in computer science

**Solving linear systems:** a system `Ax=b` is solvable precisely when `b` belongs to the column space of `A`. Matrix rank helps determine independent constraints and the consistency of the system.

**Data representation:** feature vectors can form a spanning set for a representation space. If a feature is a linear combination of other features, it may add no new linear information.

**Computer graphics:** positions, directions, and transformations in 2D/3D space are often represented as linear combinations of basis vectors.

**Machine learning:** linear transformations, linear models, and principal component analysis rely on representing vectors in spaces spanned by chosen directions.

**Signal processing:** a finite discrete signal can be represented as a linear combination of basis signals; coefficients represent the contribution of each component.

**Compression and dimensionality reduction:** if data lies close to a low-dimensional subspace, we can approximate the data by linear combinations of a small number of basis directions. The approximation quality depends on the allowed error and the method used to choose the directions.

## 14. Distinguishing span from convex hull and affine combinations

The span uses arbitrary coefficients in the field, so negative coefficients are allowed and the sum of coefficients does not need to equal `1`.

An **affine combination** has the form:

```text
u = a₁v₁ + ... + aₖvₖ
a₁ + ... + aₖ = 1
```

A **convex combination** is an affine combination with a stronger condition:

```text
aᵢ ≥ 0 với mọi i
Σᵢ aᵢ = 1
```

The convex hull of a set consists of all convex combinations of the elements in the set. The convex hull typically forms a region lying between the points, whereas the span is a subspace passing through the origin.

For example, `span((1,0))` is the entire horizontal axis, including points in both directions and the origin. The convex hull of the two points `(1,0)` and `(3,0)` is only the line segment connecting those two points.

## 15. Procedure for finding span and testing representation

1. Identify the vector space `V` and the scalar field `F`.
2. Write the spanning vectors as columns of a matrix `A`.
3. To find a linear combination, choose coefficients and compute the weighted sum.
4. To check whether `b` belongs to the span, solve the system `Ax=b`.
5. If the system has a solution, a solution gives the coefficients representing `b`.
6. If the system has no solution, conclude `b` does not belong to the span.
7. To determine the dimension of the span, compute the rank of the column matrix.
8. To check whether a spanning vector is redundant, test whether it is a linear combination of the remaining vectors.
9. If a basis is needed, select a linearly independent set of columns having the same column space.
10. Double-check by comparing the span before and after removing dependent vectors.

## 16. Common mistakes

1. **Confusing linear combinations with simple addition:** each vector may be multiplied by an arbitrary coefficient.
2. **Forgetting the scalar field:** coefficients must belong to the field used to define the vector space.
3. **Thinking the span consists only of the initial vectors:** it consists of all linear combinations of them.
4. **Assuming a spanning set must be linearly independent:** a spanning set can be redundant.
5. **Assuming the number of vectors equals the dimension:** this holds only when the set of vectors is independent and spans the corresponding space.
6. **Confusing an affine line with a subspace:** a subspace must contain the origin.
7. **Using convex combinations instead of linear combinations:** convex combinations require non-negative coefficients whose sum equals `1`.
8. **Concluding `b` belongs to the span solely from the number of equations:** one must verify that the system `Ax=b` has a solution.
9. **Overlooking dependent columns when computing rank:** the number of columns can exceed the dimension of the column space.
10. **Confusing the number of solutions of `Ax=b` with membership in the span:** only at least one solution is needed for `b` to belong to the column space.
11. **Using infinite sums in the basic definition of span:** ordinary linear combinations contain only finitely many nonzero terms.
12. **Assuming every set of fewer than `n` vectors is independent:** a set with fewer than `n` vectors can still be dependent; it merely cannot span the entire `n`-dimensional space.

## 17. Self-check

1. What form does a linear combination of `v₁,...,vₖ` take? Answer: `a₁v₁+...+aₖvₖ` with coefficients in the field.
2. What does `span(S)` consist of? All finite linear combinations of the vectors in `S`.
3. Why does `span(S)` always contain the zero vector? Choose all coefficients equal to `0`.
4. Why is `span(S)` a subspace? It contains the zero vector and is closed under vector addition and scalar multiplication.
5. What is the condition for `b` to belong to `span(v₁,...,vₖ)`? The system `a₁v₁+...+aₖvₖ=b` has a solution.
6. What is the column space of a matrix `A`? The set of all linear combinations of its columns, equivalently `{Ax}`.
7. What does the rank of a matrix represent? The dimension of the column space.
8. Can a spanning set contain dependent vectors? Yes; dependent vectors can be redundant.
9. In `ℝ³`, what geometric figure does a nonzero vector span? A line through the origin.
10. In `ℝ³`, what space do two linearly independent vectors span? A plane through the origin.
11. When does a set of exactly `n` vectors span an `n`-dimensional space? If and only if the vectors are linearly independent.
12. Does a span over `ℚ` necessarily equal the span over `ℝ`? No; the scalar field changes the set of allowed combinations.
13. In what condition does a convex combination differ from a linear combination? Coefficients must be non-negative and sum to `1`.
14. What does a solvable system `Ax=b` mean in terms of span? `b` belongs to the column space of `A`.

Linear combinations describe how to combine vectors using scalar coefficients; the span gathers all results that can be produced from those combinations. The span is always the smallest subspace containing the initial set of vectors. When switching to matrices, the representation problem becomes solving `Ax=b`, while the dimension of the span is measured by the rank. This is an important bridge between linear algebra, data representation, and algorithms in computer science.

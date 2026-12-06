# LU decomposition and solving multiple right-hand sides

In the **Computer Science Mathematical Foundations** module, matrix decompositions turn a linear problem into structured steps that are easy to solve and reuse. **LU decomposition** expresses a coefficient matrix as the product of a lower triangular matrix and an upper triangular matrix. After decomposing once, we can solve multiple systems with the same coefficient matrix but different right-hand sides using only forward substitution and back substitution. This is an efficient approach in simulations, optimization, data processing, and scientific problems requiring solving multiple linear systems.

## 1. The linear system problem

Consider the linear system:

```text
A x = b
```

Where:

- `A∈ℝ^{n×n}` is the coefficient matrix.
- `x∈ℝⁿ` is the unknown vector to find.
- `b∈ℝⁿ` is the known right-hand side vector.

If `A` is invertible, the system has a unique solution `x=A⁻¹b`. However, in numerical computing, we usually do not compute the inverse matrix explicitly. We use transformations and decompositions to solve the system directly, which is usually more accurate and less costly.

In many applications, the matrix `A` stays fixed while the right-hand side changes:

```text
A x₁ = b₁
A x₂ = b₂
...
A xₖ = bₖ
```

For example, a network model has the same connection structure yet multiple different load sources; or a simulation problem needs to solve the same operator under multiple boundary conditions. If we decompose `A` separately for each right-hand side, we repeat the expensive part of the computation. LU decomposition allows reusing the result.

## 2. The idea of LU decomposition

LU decomposition finds two matrices:

- `L` (lower triangular): a lower triangular matrix, with entries above the main diagonal equal to `0`.
- `U` (upper triangular): an upper triangular matrix, with entries below the main diagonal equal to `0`.

We want to write:

```text
A = L U
```

With the commonly used Doolittle convention, the diagonal of `L` consists entirely of `1`s. Then the Gaussian elimination multipliers are stored in `L`, while the matrix after elimination lies in `U`.

General form example:

```text
L = [1    0    0 ]
    [l₂₁  1    0 ]
    [l₃₁  l₃₂  1 ]

U = [u₁₁  u₁₂  u₁₃]
    [0    u₂₂  u₂₃]
    [0    0    u₃₃]
```

LU decomposition can be viewed as a way of recording Gaussian elimination: the multipliers used to eliminate entries below pivots are stored in `L`, while the final upper triangular matrix is `U`.

## 3. From Gaussian elimination to two triangular systems

Suppose `A=LU`. The original system:

```text
A x = b
```

becomes:

```text
L U x = b
```

Introduce the intermediate variable `y=Ux`. We solve in two steps:

```text
L y = b       (thế tiến)
U x = y       (thế lùi)
```

Since `L` is lower triangular, we find the components of `y` sequentially from top to bottom. Since `U` is upper triangular, we find the components of `x` sequentially from bottom to top.

The key point is that `L` and `U` depend only on `A`, not on `b`. When changing the right-hand side, we keep the decomposition and only re-solve the two triangular systems.

## 4. Forward substitution with a lower triangular matrix

Let `L` be an invertible lower triangular matrix. The system `Ly=b` is solved sequentially:

```text
y₁ = b₁/l₁₁

yᵢ = (bᵢ - Σⱼ₌₁ⁱ⁻¹ lᵢⱼ yⱼ) / lᵢᵢ
```

With Doolittle decomposition, `lᵢᵢ=1`, so the formula simplifies to:

```text
yᵢ = bᵢ - Σⱼ₌₁ⁱ⁻¹ lᵢⱼ yⱼ
```

We compute `y₁` first, then use it to compute `y₂`, continuing up to `yₙ`. This is **forward substitution**.

## 5. Back substitution with an upper triangular matrix

After finding `y`, we solve `Ux=y` from the bottom row upward:

```text
xₙ = yₙ/uₙₙ

xᵢ = (yᵢ - Σⱼ₌ᵢ₊₁ⁿ uᵢⱼ xⱼ) / uᵢᵢ
```

We find `xₙ` first, then `xₙ₋₁`, and continue up to `x₁`. This is **back substitution**.

Both forward substitution and back substitution require roughly `O(n²)` operations for a dense `n×n` matrix, lower than the `O(n³)` cost of LU decomposition.

## 6. Complete example: LU decomposition of a 3×3 matrix

Consider the matrix:

```text
A = [ 2   1   1 ]
    [ 4  -6   0 ]
    [-2   7   2 ]
```

We perform Gaussian elimination without row swaps.

**Step 1.** The first pivot is `2`. The elimination multipliers:

```text
l₂₁ = 4/2 = 2
l₃₁ = -2/2 = -1
```

Eliminate entries below the first pivot:

```text
R₂ ← R₂ - 2R₁ = [0, -8, -2]
R₃ ← R₃ + R₁  = [0,  8,  3]
```

**Step 2.** The second pivot is `-8`. The elimination multiplier:

```text
l₃₂ = 8/(-8) = -1
```

Eliminate the remaining entry below the pivot:

```text
R₃ ← R₃ - (-1)R₂
   = R₃ + R₂
   = [0, 0, 1]
```

The resulting upper triangular matrix:

```text
U = [ 2   1   1 ]
    [ 0  -8  -2 ]
    [ 0   0   1 ]
```

The multipliers are placed into matrix `L`, with `1`s on the diagonal:

```text
L = [ 1   0   0 ]
    [ 2   1   0 ]
    [-1  -1   1 ]
```

Thus:

```text
A = L U
```

Check the multiplication:

```text
L U = [ 2   1   1 ]
      [ 4  -6   0 ]
      [-2   7   2 ]
    = A
```

The decomposition is verified correct.

## 7. Solving the first system using the existing decomposition

With matrix `A` from the example above, consider:

```text
A x₁ = b₁

b₁ = [ 5 ]
     [-2 ]
     [ 9 ]
```

Since `A=LU`, first solve `Ly₁=b₁`:

```text
[ 1   0   0 ][y₁₁]   [ 5 ]
[ 2   1   0 ][y₁₂] = [-2 ]
[-1  -1   1 ][y₁₃]   [ 9 ]
```

Forward substitution:

```text
y₁₁ = 5
2y₁₁ + y₁₂ = -2  ⇒  y₁₂ = -12
-y₁₁ - y₁₂ + y₁₃ = 9  ⇒  y₁₃ = 2
```

Hence:

```text
y₁ = [  5 ]
     [-12 ]
     [  2 ]
```

Next solve `Ux₁=y₁`:

```text
  x₁₃ = 2
 -8x₁₂ - 2x₁₃ = -12  ⇒  x₁₂ = 1
 2x₁₁ + x₁₂ + x₁₃ = 5  ⇒  x₁₁ = 1
```

The solution is:

```text
x₁ = [1]
     [1]
     [2]
```

Direct check:

```text
A x₁ = [2·1 + 1·1 + 1·2]   [ 5 ]
       [4·1 - 6·1 + 0·2] = [-2 ]
       [-2·1 + 7·1 + 2·2] [ 9 ]
```

The result equals `b₁`.

## 8. Solving multiple systems with the same matrix

Suppose we need to solve `k` systems with the same matrix `A`:

```text
A x₁ = b₁
A x₂ = b₂
...
A xₖ = bₖ
```

Place the right-hand side vectors as columns of matrix `B`, and the solutions as columns of matrix `X`:

```text
B = [b₁ b₂ ... bₖ]
X = [x₁ x₂ ... xₖ]
```

Then all systems are written compactly:

```text
A X = B
```

Decompose `A=LU` once:

```text
L U X = B
```

Set `Y=UX`. We solve two triangular matrix systems:

```text
L Y = B
U X = Y
```

Each column of `Y` is the solution of a forward-substitution system with the corresponding right-hand side; each column of `X` is the solution after back substitution. The systems can be processed simultaneously across multiple columns.

This is the main benefit of LU decomposition: the decomposition cost is paid only once, and afterwards each new right-hand side only needs two triangular solves.

## 9. Example of two right-hand sides sharing L and U

Continuing with:

```text
L = [ 1   0   0 ]
    [ 2   1   0 ]
    [-1  -1   1 ]

U = [ 2   1   1 ]
    [ 0  -8  -2 ]
    [ 0   0   1 ]
```

We already solved the first right-hand side `b₁=(5,-2,9)ᵀ` and obtained `x₁=(1,1,2)ᵀ`. Now consider the second right-hand side:

```text
b₂ = [1]
     [0]
     [3]
```

**Forward substitution:** solve `Ly₂=b₂`:

```text
y₂₁ = 1
2y₂₁ + y₂₂ = 0  ⇒  y₂₂ = -2
-y₂₁ - y₂₂ + y₂₃ = 3  ⇒  y₂₃ = 2
```

Hence:

```text
y₂ = [ 1]
     [-2]
     [ 2]
```

**Back substitution:** solve `Ux₂=y₂`:

```text
x₂₃ = 2
-8x₂₂ - 2·2 = -2  ⇒  x₂₂ = -1/4
2x₂₁ + (-1/4) + 2 = 1  ⇒  x₂₁ = -3/8
```

Thus:

```text
x₂ = [-3/8]
     [-1/4]
     [  2 ]
```

Check:

```text
A x₂ = [1]
       [0]
       [3] = b₂
```

We solved the second system without re-decomposing `A`.

## 10. Writing multiple right-hand sides as one matrix solve

With the two right-hand sides above, set:

```text
B = [ 5   1 ]
    [-2   0 ]
    [ 9   3 ]
```

Forward substitution for the whole matrix:

```text
L Y = B

Y = [  5    1 ]
    [-12   -2 ]
    [  2    2 ]
```

Back substitution:

```text
U X = Y

X = [ 1   -3/8 ]
    [ 1   -1/4 ]
    [ 2     2  ]
```

Each column of `X` is the solution corresponding to the corresponding column of `B`. Writing this in matrix form makes clear that the same `L,U` decomposition is used for all right-hand sides.

## 11. LU decomposition with row swaps: PA = LU

Gaussian elimination cannot always proceed without row swaps. If the current pivot is `0`, the division to compute elimination multipliers is undefined, even though the original matrix may still be invertible.

Example:

```text
A = [0  2  1]
    [1  1  0]
    [2  0  1]
```

The first pivot equals `0`, yet the matrix is nonsingular. We need to swap rows to bring a nonzero entry into the pivot position.

With **partial pivoting**, at each column we select the entry with the largest absolute value in the uneliminated part of the column, and swap the corresponding row into the pivot position. The decomposition is usually written:

```text
P A = L U
```

Where `P` is a permutation matrix representing the row swaps. When solving the original system `Ax=b`, we must apply the same permutation to the right-hand side:

```text
P A x = P b
L U x = P b
```

Therefore the procedure becomes:

```text
L y = P b
U x = y
```

One must not forget the permutation `P` when solving; using `b` instead of `Pb` solves a different system.

### 11.1. Decomposition example with pivoting

With the matrix `A` above, swap the first row and the third row:

```text
P A = [2  0  1]
      [1  1  0]
      [0  2  1]
```

A corresponding decomposition is:

```text
L = [1    0  0]
    [1/2  1  0]
    [0    2  1]

U = [2  0   1 ]
    [0  1  -1/2]
    [0  0   2 ]
```

We have `PA=LU`. When solving the system, the right-hand side is also permuted by `P` before forward substitution.

## 12. Decomposition conventions

LU decomposition does not have only one convention for the diagonal:

| Convention | Common form |
|---|---|
| Doolittle | `A=LU`, diagonal of `L` equals `1` |
| Crout | `A=LU`, diagonal of `U` equals `1` |

The conventions distribute factors between `L` and `U` differently yet represent the same idea. When reading results from software or literature, check which convention is used.

In practice, many libraries use decomposition with row permutations. Interfaces may return `P,L,U`, or return a single packed array storing the entries of `L` and `U` along with a permutation vector.

## 13. Existence conditions and pivots

An unpivoted decomposition `A=LU` with unit diagonal `L` exists via the Gaussian elimination procedure if all pivots needed for division are nonzero. A familiar sufficient condition is that all leading principal minors of `A` are nonzero.

An invertible matrix does not necessarily have an unpivoted LU decomposition in its original row order. For example, a matrix whose first pivot is `0` can still be invertible; row swaps handle that case.

With partial pivoting, we find a decomposition `PA=LU` for an invertible matrix in exact arithmetic, with nonzero pivots. If the matrix is singular or nearly singular, the algorithm may detect a zero or very small pivot; in that case one must examine rank, system consistency, and numerical stability.

## 14. Computational cost and reuse benefit

For a dense `n×n` matrix, the leading-order cost of LU decomposition is `O(n³)`. Specifically, an unpivoted Doolittle decomposition costs approximately `2n³/3` arithmetic operations at leading order.

Each triangular solve with one right-hand side requires `O(n²)` operations. With `k` right-hand sides, the cost of solving the two triangular systems is of order `O(n²k)`.

Therefore:

| Approach | Leading-order cost |
|---|---:|
| Re-decompose for each right-hand side | `O(kn³)` |
| Decompose once, solve `k` right-hand sides | `O(n³ + kn²)` |

When `k` is large, the savings are substantial. The benefit increases when the same matrix is used across many time steps or many simulation scenarios.

LU decomposition also avoids explicitly forming `A⁻¹`. To compute `A⁻¹` numerically, we can solve `AX=I`, still using one decomposition and multiple right-hand sides consisting of the columns of the identity matrix.

## 15. Pseudocode for LU decomposition with partial pivoting

The following pseudocode illustrates Doolittle with partial pivoting. `U` starts as a copy of `A`, `L` starts as the identity matrix, and `P` records row permutations.

```text
LU_PartialPivot(A):
    U = copy(A)
    L = identity(n)
    P = identity(n)

    for k = 1 .. n:
        p = argmax(i = k .. n) |U[i,k]|

        if U[p,k] is numerically zero:
            report singular or rank-deficient matrix

        swap rows k and p in U
        swap rows k and p in P
        swap L[k,1..k-1] with L[p,1..k-1]

        for i = k+1 .. n:
            L[i,k] = U[i,k] / U[k,k]
            U[i,k..n] = U[i,k..n] - L[i,k] * U[k,k..n]

    return P, L, U
```

When swapping rows at step `k`, one must also swap the multipliers already stored in earlier columns of `L` (from `1` to `k−1`). If one swaps rows only in `U` and forgets the already computed part of `L`, the identity `PA=LU` will no longer hold.

The pivot-check threshold in floating-point arithmetic should be chosen based on data scale and machine precision; comparing against exact `0` may not suffice to detect overly small pivots.

## 16. Pseudocode for solving multiple right-hand sides

After obtaining `P,L,U`, we solve `AX=B` by:

```text
SolveWithLU(P, L, U, B):
    PB = P * B
    Y = forward_substitution(L, PB)
    X = backward_substitution(U, Y)
    return X
```

Here `B` can be a vector or a multi-column matrix. If it is a matrix, the substitutions are performed column by column or via block matrix operations.

There is no need to explicitly multiply by `L⁻¹` or `U⁻¹`. Forward and back substitution are the efficient ways to solve triangular systems.

## 17. Numerical stability and problem conditioning

Partial pivoting generally improves stability compared to unpivoted Gaussian elimination because it avoids dividing by an overly small pivot when a larger pivot is available in the column. However, it does not guarantee that every problem yields a completely accurate solution.

One must distinguish two issues:

- **Conditioning of the problem:** whether matrix `A` is sensitive to perturbations in the data. A matrix with a large condition number can cause small input errors to produce large changes in the solution.
- **Stability of the algorithm:** whether the LU computation amplifies rounding errors significantly. Pivoting is a technique that helps control this risk.

A stably computed decomposition cannot eliminate the inherent ill-conditioning of a problem. In applications, one should check the residual:

```text
r = b - A x
```

and can use the relative residual:

```text
||b-Ax|| / (||A||·||x|| + ||b||)
```

A small residual indicates the solution nearly satisfies the entered system, yet if `A` is ill-conditioned the solution can still be sensitive to the original data.

## 18. Sparse matrices and fill-in

In some applications such as grid simulations, networks, or finite element methods, the matrix `A` has many `0` entries. This is a **sparse matrix**.

LU decomposition can create nonzero entries at positions that were originally `0`; this phenomenon is called **fill-in**. Fill-in increases memory usage and computational cost.

For sparse matrices, algorithms often use row/column permutation orderings to reduce fill-in, such as minimum degree or nested dissection strategies. These methods supplement numerical pivoting with the goal of optimizing sparse structure.

## 19. When should LU decomposition be used?

LU decomposition is suitable when:

- Multiple systems need to be solved with the same coefficient matrix `A` and multiple right-hand sides.
- The matrix is square and can be decomposed with appropriate pivoting.
- Systems must be solved repeatedly in simulations or optimization.
- One wants to avoid explicit matrix inversion.
- An intermediate structure is needed to solve multiple right-hand sides or compute determinants.

LU is not the only choice for every system. For symmetric positive definite matrices, Cholesky decomposition is usually more economical. For very large and sparse matrices, iterative methods may be more suitable. If the matrix is singular or nearly singular, QR decomposition or SVD can be more useful for rank analysis and least squares problems.

## 20. Quantities that can be derived from LU

With decomposition `PA=LU`, `P` is a permutation matrix, `L` is lower triangular with unit diagonal, and `U` is upper triangular. Since `det(L)=1` and `det(P)=±1`:

```text
det(P) det(A) = det(L) det(U)
det(A) = det(P) det(U)
```

Thus the determinant of `A` can be computed from the product of the diagonal entries of `U`, combined with the permutation sign. In floating-point arithmetic, one should not directly multiply many small/large numbers if the goal is to avoid overflow or underflow; one can use the log of absolute values and track the sign.

LU also helps solve multiple systems, check invertibility via pivots, and compute several matrix-related quantities without repeating Gaussian elimination from scratch.

## 21. Common mistakes

1. **Confusing product order:** with convention `PA=LU`, the system is transformed into `LUx=Pb`.
2. **Forgetting to permute the right-hand side:** one must solve `Ly=Pb`, not `Ly=b`, when `P` is not the identity matrix.
3. **Re-decomposing for each right-hand side:** if `A` does not change, reuse `L,U`.
4. **Computing an explicit inverse to solve a system:** usually one should use decomposition and triangular substitution.
5. **Confusing forward substitution with back substitution:** lower triangular matrices are solved top-down; upper triangular matrices are solved bottom-up.
6. **Forgetting the diagonal:** substitution formulas must divide by `lᵢᵢ` or `uᵢᵢ`; Doolittle decomposition has `lᵢᵢ=1`.
7. **Assuming every invertible matrix has unpivoted LU in its original order:** a `0` pivot can force row swaps.
8. **Swapping rows in `U` without swapping the already computed part of `L`:** when pivoting, one must swap previous columns of `L` accordingly.
9. **Treating very small pivots as safe:** dividing by a small pivot can amplify rounding errors.
10. **Equating algorithm stability with problem conditioning:** pivoting cannot fix an inherently ill-conditioned matrix.
11. **Thinking LU is always cheap for every sparse matrix:** fill-in can make the decomposition expensive.
12. **Treating a small residual as a guarantee of an accurate solution:** problem sensitivity also depends on the condition number of `A`.
13. **Confusing `A=LU` with `PA=LU`:** one must explicitly state whether permutation is present.

## 22. Procedure for solving multiple systems with the same matrix

1. Verify whether the coefficient matrix `A` is genuinely identical across the systems.
2. Check the size and structure of `A`; choose LU with pivoting if needed.
3. Compute `P,L,U` once such that `PA=LU`.
4. For each new right-hand side `bⱼ`, compute `Pbⱼ` using the same permutation.
5. Solve `Lyⱼ=Pbⱼ` by forward substitution.
6. Solve `Uxⱼ=yⱼ` by back substitution.
7. If there are multiple right-hand sides, group them into a matrix `B` and solve `LY=PB`, `UX=Y`.
8. Check the residual `bⱼ-Axⱼ` for each solution.
9. Reuse `P,L,U` for all subsequent right-hand sides while `A` remains unchanged.
10. If `A` changes, re-evaluate the decomposition; do not use old LU results for a new matrix.

## 23. Self-check

1. In what form does LU decomposition write a matrix `A`? Answer: `A=LU`, or `PA=LU` when row permutations are present.
2. What structure do `L` and `U` have? `L` is lower triangular, `U` is upper triangular.
3. In the Doolittle convention, what is the diagonal of `L` equal to? Equal to `1`.
4. If `A=LU`, through which two systems is `Ax=b` solved? `Ly=b` then `Ux=y`.
5. In which direction is forward substitution performed? From the first row down to the last row.
6. In which direction is back substitution performed? From the last row up to the first row.
7. If `PA=LU`, what must the right-hand side be transformed into? `Pb`.
8. Why can LU be reused for multiple systems? Because `L,U` depend on `A`, not on the right-hand side.
9. How is a system with multiple right-hand sides written compactly? `AX=B`.
10. After decomposition, through which two steps is the matrix system solved? `LY=PB`, then `UX=Y`.
11. What is the order of cost of LU decomposition for a dense matrix? `O(n³)`.
12. What is the order of cost of solving for one right-hand side after having LU? `O(n²)`.
13. Why is pivoting needed? To avoid `0` or overly small pivots and improve numerical stability.
14. How does partial pivoting choose a pivot? Choose the entry with the largest absolute value in the uneliminated part of the column.
15. Why must the already computed part of `L` be swapped when swapping rows? To preserve the identity `PA=LU`.
16. Does LU decomposition solve all ill-conditioning issues? No; pivoting supports algorithm stability but does not eliminate the inherent sensitivity of the problem.

LU decomposition turns a linear system into two triangular systems that can be solved by forward and back substitution. When multiple solutions are needed for the same coefficient matrix, decompose once and collect the right-hand sides into a matrix `B`; solve `LY=PB` and `UX=Y` to obtain all solutions. Reusing the decomposition significantly reduces cost, while pivoting, checking residuals, and assessing matrix conditioning help control the reliability of numerical results.
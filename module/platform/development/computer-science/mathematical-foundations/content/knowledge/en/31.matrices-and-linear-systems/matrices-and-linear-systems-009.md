# Invertible matrices and solving linear systems

A square matrix is **invertible** when there exists another matrix that can be multiplied with it on both sides to yield the identity matrix. When that happens, the system of linear equations \(A\mathbf x=\mathbf b\) has a unique solution for every right-hand side \(\mathbf b\), and the solution is expressed by:

\[
\boxed{\mathbf x=A^{-1}\mathbf b}
\]

An invertible matrix is therefore directly connected to uniqueness of solutions, matrix rank, determinant, and linear independence of columns. If the matrix is not invertible, the system can still have solutions, but depending on the right-hand side the system may have no solution or infinitely many solutions.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic connects linear transformations, solving systems of equations, vector space structure, and computation. The lesson presents the definition, equivalent criteria, how to find the inverse matrix by Gauss–Jordan elimination, how to classify solutions using rank and determinant, as well as considerations when solving systems on a computer.

## 1. Systems of linear equations in matrix form

A system of \(m\) linear equations in \(n\) unknowns can be written:

\[
\begin{cases}
a_{11}x_1+\cdots+a_{1n}x_n=b_1\\
a_{21}x_1+\cdots+a_{2n}x_n=b_2\\
\qquad\vdots\\
a_{m1}x_1+\cdots+a_{mn}x_n=b_m
\end{cases}
\]

Let the coefficient matrix be:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}
\]

the vector of unknowns:

\[
\mathbf x=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
\]

and the right-hand side vector:

\[
\mathbf b=
\begin{bmatrix}
b_1\\b_2\\\vdots\\b_m
\end{bmatrix}
\]

Then the system has the compact form:

\[
\boxed{A\mathbf x=\mathbf b}
\]

The matrix \(A\) has dimensions \(m\times n\). The system has \(n\) unknowns, but the number of equations \(m\) may differ from \(n\).

The lesson on invertible matrices focuses first on the case where \(A\) is square \(n\times n\). A non-square matrix does not have a two-sided inverse in the usual sense, though it may have a left inverse or a right inverse.

## 2. Identity matrix and definition of an invertible matrix

The identity matrix of order \(n\), denoted \(I_n\), is a square matrix whose elements on the main diagonal equal 1 and all remaining elements equal 0:

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}
\]

For every matrix \(A\) of compatible dimensions:

\[
AI_n=I_nA=A
\]

A square matrix \(A\) of order \(n\) is called **invertible** (or nonsingular) if there exists a matrix \(B\) of the same order such that:

\[
\boxed{AB=BA=I_n}
\]

The matrix \(B\) is called the **inverse matrix** of \(A\), denoted:

\[
B=A^{-1}
\]

Therefore:

\[
AA^{-1}=A^{-1}A=I_n
\]

If \(A\) is invertible, its inverse is unique. Indeed, if \(B,C\) are both inverses of \(A\), then:

\[
B=BI_n=B(AC)=(BA)C=I_nC=C
\]

Thus we can use the notation \(A^{-1}\) without ambiguity.

### 2.1. Example of an invertible matrix

Consider:

\[
A=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\]

We can verify that:

\[
A^{-1}=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\]

because:

\[
AA^{-1}
=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
=
\begin{bmatrix}
1&0\\
0&1
\end{bmatrix}
\]

and multiplying in the reverse order also gives \(A^{-1}A=I_2\).

### 2.2. Non-invertible matrix

Consider:

\[
C=
\begin{bmatrix}
1&2\\
2&4
\end{bmatrix}
\]

The second row is twice the first row; the two columns are also linearly dependent. There exists no matrix \(C^{-1}\) satisfying \(CC^{-1}=C^{-1}C=I_2\). Such a matrix is called **singular**.

## 3. Equivalent criteria for an invertible matrix

For a square matrix \(A\in\mathbb F^{n\times n}\) over a field \(\mathbb F\), the following statements are equivalent:

1. \(A\) is invertible.
2. \(A\mathbf x=\mathbf 0\) has only the solution \(\mathbf x=\mathbf 0\).
3. The columns of \(A\) are linearly independent.
4. The columns of \(A\) span all of \(\mathbb F^n\).
5. \(\operatorname{rank}(A)=n\).
6. \(\det(A)\ne0\).
7. \(A\mathbf x=\mathbf b\) has a unique solution for every \(\mathbf b\in\mathbb F^n\).
8. The linear map \(\mathbf x\mapsto A\mathbf x\) is bijective.

These are different perspectives on the same property. We can choose the criterion suited to the data at hand: use the determinant for small matrices, rank and Gaussian elimination for general systems, or uniqueness of solutions to reason about a problem.

### 3.1. Invertibility is equivalent to the homogeneous system having only the zero solution

If \(A\) is invertible and:

\[
A\mathbf x=\mathbf 0
\]

then multiplying both sides by \(A^{-1}\):

\[
A^{-1}A\mathbf x=A^{-1}\mathbf 0
\]

yields:

\[
\mathbf x=\mathbf 0
\]

Conversely, if the homogeneous system has only the zero solution, by the rank–nullity theorem, the solution space has dimension 0. Since \(A\) has \(n\) columns:

\[
\operatorname{rank}(A)=n
\]

For a square matrix of order \(n\), full rank guarantees that the linear map is bijective and an inverse exists.

### 3.2. Invertibility is equivalent to linearly independent columns

Write the columns of \(A\) as:

\[
A=[\mathbf a_1\ \mathbf a_2\ \cdots\ \mathbf a_n]
\]

Then:

\[
A\mathbf x=\mathbf 0
\]

is equivalent to:

\[
x_1\mathbf a_1+\cdots+x_n\mathbf a_n=\mathbf 0
\]

The system has only the zero solution if and only if the columns are linearly independent. Therefore:

\[
A\text{ is invertible}
\iff
\{\mathbf a_1,\ldots,\mathbf a_n\}
\text{ is linearly independent}
\]

### 3.3. Invertibility is equivalent to full rank

Since \(A\) has \(n\) columns:

\[
\operatorname{rank}(A)\le n
\]

The rank equals \(n\) when all columns are independent. For a square matrix, that also means the columns form a basis of \(\mathbb F^n\). Therefore:

\[
\boxed{
A\text{ is invertible}
\iff\operatorname{rank}(A)=n
}
\]

### 3.4. Invertibility is equivalent to a nonzero determinant

The determinant of a square matrix measures the signed volume scaling factor of the linear transformation. If the determinant equals 0, the transformation collapses at least one dimension, so it cannot be inverted.

Therefore:

\[
\boxed{
A\text{ is invertible}
\iff\det(A)\ne0
}
\]

## 4. Inverse formula for a \(2\times2\) matrix

For:

\[
A=
\begin{bmatrix}
a&b\\
c&d
\end{bmatrix}
\]

the determinant is:

\[
\det(A)=ad-bc
\]

If \(ad-bc\ne0\), the inverse matrix is:

\[
\boxed{
A^{-1}
=
\frac1{ad-bc}
\begin{bmatrix}
d&-b\\
-c&a
\end{bmatrix}
}
\]

If \(ad-bc=0\), the matrix is not invertible.

Example:

\[
A=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\]

We have:

\[
\det(A)=2\cdot3-1\cdot5=1
\]

Therefore:

\[
A^{-1}
=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\]

This formula is convenient for order-2 matrices. For larger matrices, computing the inverse via Gauss–Jordan elimination or matrix factorization is usually more appropriate.

## 5. Computing the inverse via Gauss–Jordan

The Gauss–Jordan method finds the inverse by transforming the augmented matrix:

\[
[A\mid I_n]
\]

If \(A\) is invertible, we use elementary row operations to reduce the left block to the identity matrix. Then the right block becomes \(A^{-1}\):

\[
\boxed{
[A\mid I_n]
\longrightarrow
[I_n\mid A^{-1}]
}
\]

Elementary row operations consist of:

- Swapping two rows.
- Multiplying a row by a nonzero scalar.
- Adding a multiple of another row to a row.

Each operation corresponds to left multiplication by an invertible elementary matrix. Therefore, when the left block transforms into \(I_n\), the product of the elementary matrices is precisely \(A^{-1}\).

### 5.1. Steps to execute

1. Write the augmented matrix \([A\mid I_n]\).
2. Choose a pivot in the first column; if the pivot element equals 0, swap rows to find a nonzero pivot.
3. Divide the pivot row so the pivot equals 1.
4. Eliminate the nonzero elements in the same column, both above and below the pivot.
5. Continue for the remaining columns.
6. If the left block becomes \(I_n\), the right block is the inverse.
7. If \(n\) pivots cannot be formed, the matrix is not invertible.

### 5.2. Example

With:

\[
A=
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\]

we start with:

\[
\left[
\begin{array}{cc|cc}
2&1&1&0\\
5&3&0&1
\end{array}
\right]
\]

Divide the first row by 2, then eliminate the element 5 in the second row:

\[
\left[
\begin{array}{cc|cc}
1&\frac12&\frac12&0\\
0&\frac12&-\frac52&1
\end{array}
\right]
\]

Multiply the second row by 2:

\[
\left[
\begin{array}{cc|cc}
1&\frac12&\frac12&0\\
0&1&-5&2
\end{array}
\right]
\]

Eliminate \(1/2\) in the first row:

\[
\left[
\begin{array}{cc|cc}
1&0&3&-1\\
0&1&-5&2
\end{array}
\right]
\]

Thus:

\[
\boxed{
A^{-1}=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
}
\]

### 5.3. Gauss–Jordan pseudocode

~~~text
inverse(A):
    n = number_of_rows(A)
    if number_of_columns(A) != n:
        return NOT_SQUARE

    M = concatenate(A, identity(n))

    for col in 0..n-1:
        pivot = find_nonzero_pivot(M, col, col..n-1)

        if pivot does not exist:
            return SINGULAR

        swap_rows(M, col, pivot)
        divide_row(M, col, M[col, col])

        for row in 0..n-1:
            if row != col:
                factor = M[row, col]
                M[row] = M[row] - factor * M[col]

    return right_half(M)
~~~

The pseudocode describes the exact algebraic algorithm. When computing with floating-point numbers, pivoting and a tolerance threshold must be used instead of checking whether an element is strictly equal to 0.

## 6. Solving a system using the inverse matrix

Consider a square system:

\[
A\mathbf x=\mathbf b
\]

If \(A\) is invertible, multiply both sides on the left by \(A^{-1}\):

\[
A^{-1}A\mathbf x=A^{-1}\mathbf b
\]

It follows that:

\[
\boxed{\mathbf x=A^{-1}\mathbf b}
\]

The solution exists and is unique for every \(\mathbf b\).

### 6.1. Example of solving a system

Consider the system:

\[
\begin{cases}
2x+y=7\\
5x+3y=18
\end{cases}
\]

Write in matrix form:

\[
\begin{bmatrix}
2&1\\
5&3
\end{bmatrix}
\begin{bmatrix}
x\\y
\end{bmatrix}
=
\begin{bmatrix}
7\\18
\end{bmatrix}
\]

We already have:

\[
A^{-1}=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\]

Therefore:

\[
\begin{aligned}
\begin{bmatrix}x\\y\end{bmatrix}
&=
\begin{bmatrix}
3&-1\\
-5&2
\end{bmatrix}
\begin{bmatrix}
7\\18
\end{bmatrix}\\
&=
\begin{bmatrix}
21-18\\
-35+36
\end{bmatrix}\\
&=
\begin{bmatrix}
3\\1
\end{bmatrix}
\end{aligned}
\]

Thus the unique solution is:

\[
\boxed{x=3,\qquad y=1}
\]

We can check directly: \(2\cdot3+1=7\) and \(5\cdot3+3\cdot1=18\).

### 6.2. Why is the solution unique?

Suppose \(\mathbf x_1,\mathbf x_2\) are both solutions:

\[
A\mathbf x_1=\mathbf b,\qquad
A\mathbf x_2=\mathbf b
\]

Take the difference:

\[
A(\mathbf x_1-\mathbf x_2)=\mathbf 0
\]

Since \(A\) is invertible, the homogeneous system has only the zero solution:

\[
\mathbf x_1-\mathbf x_2=\mathbf 0
\]

so:

\[
\mathbf x_1=\mathbf x_2
\]

Therefore there cannot be two distinct solutions.

## 7. Singular matrices and systems of equations

If \(A\) is not invertible, \(A^{-1}\mathbf b\) cannot be used. However, non-invertibility does not mean the system has no solution. The system may have no solution or infinitely many solutions.

Consider:

\[
A=
\begin{bmatrix}
1&2\\
2&4
\end{bmatrix}
\]

We have:

\[
\det(A)=1\cdot4-2\cdot2=0
\]

so \(A\) is singular.

### 7.1. Infinitely many solutions case

Consider:

\[
\begin{cases}
x+2y=3\\
2x+4y=6
\end{cases}
\]

The second equation is twice the first equation. Therefore the system has only one independent constraint:

\[
x+2y=3
\]

Set \(y=t\), we get:

\[
\boxed{
x=3-2t,\qquad y=t,\quad t\in\mathbb R
}
\]

The system has infinitely many solutions.

### 7.2. No-solution case

Change the right-hand side:

\[
\begin{cases}
x+2y=3\\
2x+4y=7
\end{cases}
\]

Multiplying the first equation by 2 gives:

\[
2x+4y=6
\]

but the second equation requires \(2x+4y=7\). The two conditions contradict each other, so the system has no solution.

Thus the same singular coefficient matrix can lead to infinitely many solutions or no solution depending on \(\mathbf b\).

## 8. Classifying solutions using matrix rank

For the system:

\[
A\mathbf x=\mathbf b
\]

denote the augmented matrix:

\[
[A\mid\mathbf b]
\]

and the ranks of the two matrices as:

\[
r_A=\operatorname{rank}(A),\qquad
r_{aug}=\operatorname{rank}([A\mid\mathbf b])
\]

The Rouché–Capelli theorem states that the system has a solution if and only if:

\[
\boxed{
\operatorname{rank}(A)
=
\operatorname{rank}([A\mid\mathbf b])
}
\]

If the two ranks differ, the system has no solution.

When the system has a solution, let \(n\) be the number of unknowns:

- If \(r_A=n\), the solution is unique.
- If \(r_A<n\), the system has infinitely many solutions, with \(n-r_A\) free parameters.

We can summarize:

| Condition | Conclusion |
|---|---|
| \(\operatorname{rank}(A)<\operatorname{rank}([A\mid\mathbf b])\) | No solution |
| Both ranks equal and equal to \(n\) | Unique solution |
| Both ranks equal and less than \(n\) | Infinitely many solutions |

### 8.1. Application to square matrices

If \(A\) is a square matrix of order \(n\):

- If \(A\) is invertible, \(\operatorname{rank}(A)=n\), so the system has a unique solution for every \(\mathbf b\).
- If \(A\) is singular, \(\operatorname{rank}(A)<n\). Then there exist right-hand sides that make the system have no solution; if the system is consistent, it has infinitely many solutions.

The key point is that singularity only tells us the map is neither one-to-one nor onto the entire space; it does not by itself determine whether a specific right-hand side belongs to the image of \(A\).

## 9. Homogeneous systems and solution space

A homogeneous system has the form:

\[
A\mathbf x=\mathbf 0
\]

This system always has at least the zero solution:

\[
\mathbf x=\mathbf 0
\]

If \(A\) is invertible, this is the unique solution.

If \(A\) is singular, the system has nonzero solutions. The set of all solutions forms a subspace called the **null space** or **kernel** of \(A\):

\[
\ker(A)=\{\mathbf x\mid A\mathbf x=\mathbf 0\}
\]

By the rank–nullity theorem:

\[
\boxed{
\operatorname{rank}(A)+\operatorname{nullity}(A)=n
}
\]

where \(n\) is the number of columns of \(A\), and nullity is the dimension of \(\ker(A)\).

For a square matrix:

\[
A\text{ is invertible}
\iff\ker(A)=\{\mathbf 0\}
\]

This is the direct connection between an invertible matrix and linear independence of the columns.

## 10. Determinants and linear transformations

A square matrix \(A\) defines a linear map:

\[
T_A:\mathbb F^n\to\mathbb F^n,\qquad
T_A(\mathbf x)=A\mathbf x
\]

If \(\det(A)\ne0\), the map does not lose dimensions and can be inverted. If \(\det(A)=0\), at least one direction is collapsed into a lower-dimensional space.

In \(\mathbb R^2\), the absolute value \(|\det(A)|\) is the area scaling factor. In \(\mathbb R^3\), it is the volume scaling factor. In general dimensions, the determinant represents the signed volume scaling factor.

Therefore:

- \(|\det(A)|>1\): volume is magnified.
- \(0<|\det(A)|<1\): volume is shrunk without collapsing dimensions.
- \(\det(A)=0\): volume collapses to 0, and the transformation is not invertible.
- \(\det(A)<0\): the transformation also reverses orientation, in addition to scaling by the absolute value.

### 10.1. Effect of row operations on the determinant

Elementary row operations affect the determinant as follows:

- Swapping two rows: reverses the sign of the determinant.
- Multiplying a row by \(c\): multiplies the determinant by \(c\).
- Adding a multiple of one row to another: leaves the determinant unchanged.

Therefore, when using Gaussian elimination to compute a determinant, one must track row swaps and row scalings. When only checking invertibility via rank, there is no need to compute the specific determinant value.

## 11. Algebraic properties of inverse matrices

If \(A,B\) are invertible square matrices of the same order, and \(c\ne0\), then:

### 11.1. Inverse of a product

\[
\boxed{
(AB)^{-1}=B^{-1}A^{-1}
}
\]

The order is reversed. Indeed:

\[
(AB)(B^{-1}A^{-1})
=A(BB^{-1})A^{-1}
=AA^{-1}=I
\]

Similarly, multiplying in the reverse order also yields \(I\).

### 11.2. Inverse of a transpose

\[
\boxed{
(A^T)^{-1}=(A^{-1})^T
}
\]

### 11.3. Inverse of an inverse matrix

\[
\boxed{
(A^{-1})^{-1}=A
}
\]

### 11.4. Inverse of a scalar multiple

\[
\boxed{
(cA)^{-1}=\frac1cA^{-1}
}
\]

with \(c\ne0\).

### 11.5. Determinant of the inverse

\[
\boxed{
\det(A^{-1})=\frac1{\det(A)}
}
\]

This follows from:

\[
\det(AA^{-1})
=\det(A)\det(A^{-1})
=\det(I)=1
\]

### 11.6. Powers of a matrix

For a positive integer \(k\):

\[
\boxed{
(A^k)^{-1}=(A^{-1})^k
}
\]

These properties are often used to manipulate matrix expressions. Note that matrix multiplication is not commutative in general, so the order of factors must not be changed arbitrarily.

## 12. Adjugate formula and the inverse

For a square matrix \(A\), the adjugate matrix \(\operatorname{adj}(A)\) is the transpose of the matrix of cofactors. We have the identity:

\[
A\operatorname{adj}(A)
=
\operatorname{adj}(A)A
=
\det(A)I
\]

If \(\det(A)\ne0\), dividing both sides by the determinant gives:

\[
\boxed{
A^{-1}=
\frac{\operatorname{adj}(A)}{\det(A)}
}
\]

This formula gives an explicit expression for the inverse, useful in proofs and computations for small-order matrices. For large matrices, cofactor expansion and computing the adjugate typically require far more operations than Gaussian elimination or matrix factorization.

Do not confuse the adjugate matrix with the transpose \(A^T\). They are two different concepts.

## 13. Non-square matrices and one-sided inverses

A non-square matrix \(A\in\mathbb F^{m\times n}\) does not have a two-sided inverse of the form \(A^{-1}\) like a square matrix. However, in certain cases, it may have a left inverse or a right inverse.

### 13.1. Left inverse

A matrix \(L\in\mathbb F^{n\times m}\) is a left inverse if:

\[
LA=I_n
\]

A left inverse exists if and only if the columns of \(A\) are linearly independent:

\[
\operatorname{rank}(A)=n
\]

This requires \(n\le m\). When a left inverse exists, the map \(\mathbf x\mapsto A\mathbf x\) is injective.

### 13.2. Right inverse

A matrix \(R\in\mathbb F^{n\times m}\) is a right inverse if:

\[
AR=I_m
\]

A right inverse exists if and only if the rows of \(A\) are linearly independent:

\[
\operatorname{rank}(A)=m
\]

This requires \(m\le n\). When a right inverse exists, the map \(\mathbf x\mapsto A\mathbf x\) is surjective.

These concepts are useful in overdetermined or underdetermined systems of equations, but should not be called a two-sided inverse if the conditions \(LA=I_n\) and \(AR=I_m\) do not hold simultaneously.

## 14. Solving systems in practical computation

In theory, if \(A\) is invertible:

\[
\mathbf x=A^{-1}\mathbf b
\]

is the solution formula. Yet in numerical computation, we usually **do not compute \(A^{-1}\) explicitly** just to solve a system.

Reasons:

- Computing the entire inverse generally takes more work than directly solving for a single right-hand side.
- Computing the inverse can amplify rounding errors.
- Matrix factorizations allow reusing the structure when solving multiple systems with the same \(A\).

### 14.1. Gaussian elimination and LU decomposition

Gaussian elimination transforms the system into upper triangular form, then solves by back substitution.

LU decomposition expresses:

\[
PA=LU
\]

where \(P\) is a permutation matrix, \(L\) is lower triangular, and \(U\) is upper triangular. We solve:

\[
LU\mathbf x=P\mathbf b
\]

in two steps: forward substitution and back substitution.

When multiple systems with the same matrix \(A\) but different \(\mathbf b\) need to be solved, the LU decomposition can be computed once and reused.

### 14.2. Pivoting and numerical stability

In floating-point arithmetic, a very small pivot can cause large errors when dividing. Gaussian elimination with partial pivoting selects the element with the largest absolute value in the current column as the pivot, then swaps the corresponding row.

Pivoting does not eliminate all errors, but typically improves the numerical stability of Gaussian elimination.

### 14.3. Condition number

For an invertible matrix, the condition number with respect to a matrix norm is:

\[
\boxed{
\kappa(A)=\|A\|\|A^{-1}\|
}
\]

A large condition number indicates the problem is sensitive to perturbations: a small change in the data \(A\) or \(\mathbf b\) can produce a large change in the solution.

A matrix can be algebraically invertible yet numerically nearly singular. Then the inverse exists, yet the solution result can be sensitive to input and rounding errors.

Do not use a very small \(|\det(A)|\) alone to conclude that a matrix is nearly singular, because the determinant changes with scaling and units of rows/columns. Condition number or singular values are usually more appropriate measures.

### 14.4. Choosing a method

| Situation | Typically suitable method |
|---|---|
| \(2\times2\) matrix, by hand | Determinant and inverse formula |
| Need to prove invertibility | Equivalent criteria |
| Need to find explicit inverse | Gauss–Jordan |
| Solve a general square system | Gaussian elimination or LU decomposition |
| Solve multiple systems with same coefficient matrix | Compute LU once, solve multiple right-hand sides |
| Overdetermined system or noisy data | QR or SVD, depending on objective |
| Assess near-singularity | Condition number and singular values |

## 15. Procedure for analyzing a matrix and a system of equations

When given a matrix \(A\) and a system \(A\mathbf x=\mathbf b\), you can follow this sequence:

1. **Check dimensions:** determine whether \(A\) is square or rectangular, the number of equations, and the number of unknowns.
2. **If \(A\) is square:** test invertibility via determinant, rank, or Gaussian elimination.
3. **If invertible:** conclude the system has a unique solution for every \(\mathbf b\).
4. **If a solution is needed:** solve directly via Gaussian elimination/LU; use \(A^{-1}\mathbf b\) as a theoretical expression.
5. **If singular or rectangular:** compare the rank of \(A\) and the rank of the augmented matrix.
6. **Classify solutions:** no solution, unique solution, or infinitely many solutions.
7. **If homogeneous system:** find the kernel and use the rank–nullity theorem.
8. **If computing numerically:** consider pivoting, tolerance, and condition number.
9. **Check the result:** substitute the solution into the original system or compute the residual \(\mathbf r=\mathbf b-A\widehat{\mathbf x}\).
10. **Interpret:** clearly state the assumptions, method, and meaning of the solution.

## 16. Common mistakes

1. **Confusing a square matrix with an invertible matrix:** being square is only a necessary condition to have a two-sided inverse; the determinant must also be nonzero.
2. **Assuming a singular matrix always makes the system have no solution:** the system may have infinitely many solutions if the right-hand side is compatible.
3. **Using \(A^{-1}\mathbf b\) when \(A\) is not invertible:** this expression is undefined.
4. **Reversing the order incorrectly in the inverse of a product:** the correct formula is \((AB)^{-1}=B^{-1}A^{-1}\).
5. **Multiplying the inverse on the wrong side:** from \(A\mathbf x=\mathbf b\), multiply \(A^{-1}\) on the left.
6. **Using determinants for non-square matrices:** rank and appropriate criteria must be used instead.
7. **Confusing matrix rank with the number of nonzero rows before elimination:** reduce to echelon form first and count pivots.
8. **Concluding a system has a unique solution solely from the number of equations equaling the number of unknowns:** rank or invertibility must be checked.
9. **Computing an explicit inverse to solve every system:** in practice, Gaussian elimination or factorizations are usually more efficient and stable.
10. **Ignoring numerical errors:** small pivots and large condition numbers can make solutions sensitive to noise.
11. **Confusing left/right inverses with two-sided inverses:** a rectangular matrix may have only one of the two.
12. **Not checking the solution:** plug the solution into the original system or evaluate the residual to catch calculation errors.

## 17. Self-check exercises

**Exercise 1.** Define an invertible matrix.

**Answer:** A square matrix \(A\) is invertible if there exists \(B\) of the same order such that:

\[
AB=BA=I
\]

Then \(B=A^{-1}\).

**Exercise 2.** Is the matrix:

\[
A=\begin{bmatrix}2&1\\5&3\end{bmatrix}
\]

invertible?

**Answer:**

\[
\det(A)=2\cdot3-1\cdot5=1\ne0
\]

so it is invertible.

**Exercise 3.** Write the inverse of the matrix in Exercise 2.

**Answer:**

\[
A^{-1}=\begin{bmatrix}3&-1\\-5&2\end{bmatrix}
\]

**Exercise 4.** If \(A\) is a square matrix of order \(n\) and \(\operatorname{rank}(A)=n\), what do we conclude?

**Answer:** \(A\) is invertible; the system \(A\mathbf x=\mathbf b\) has a unique solution for every \(\mathbf b\in\mathbb F^n\).

**Exercise 5.** Can a singular square matrix produce a system with infinitely many solutions?

**Answer:** Yes. For example, the system \(x+2y=3,\ 2x+4y=6\) has infinitely many solutions.

**Exercise 6.** What is the condition for the system \(A\mathbf x=\mathbf b\) to have a solution in terms of rank?

**Answer:**

\[
\operatorname{rank}(A)=
\operatorname{rank}([A\mid\mathbf b])
\]

**Exercise 7.** For invertible square matrices \(A,B\), what is the formula for the inverse of their product?

**Answer:**

\[
(AB)^{-1}=B^{-1}A^{-1}
\]

**Exercise 8.** Why shouldn't \(A^{-1}\) always be computed explicitly to solve \(A\mathbf x=\mathbf b\)?

**Answer:** Computing the inverse is usually more costly and can be less numerically stable than Gaussian elimination or LU decomposition.

**Exercise 9.** What does an invertible matrix with a very large condition number indicate?

**Answer:** The matrix is numerically nearly singular; the solution can be very sensitive to small perturbations in the data or rounding errors.

## Conclusion

A square matrix \(A\) is invertible when there exists \(A^{-1}\) such that:

\[
AA^{-1}=A^{-1}A=I
\]

Equivalent criteria include a nonzero determinant, full rank, linearly independent columns, the homogeneous system having only the zero solution, and the system \(A\mathbf x=\mathbf b\) having a unique solution for every right-hand side.

If \(A\) is invertible, the solution is \(A^{-1}\mathbf b\). If \(A\) is singular, the ranks of the coefficient matrix and the augmented matrix must be used to distinguish no solution from infinitely many solutions. Gauss–Jordan finds the explicit inverse; Gaussian elimination and LU are usually better suited for solving systems in practical computation.

When applying these ideas, check dimensions and rank first, distinguish square matrices from invertible matrices, keep the multiplication order correct, and pay attention to numerical stability. These principles help solve linear systems accurately and clearly understand the structure of linear transformations.

# Solving linear systems in finite-precision arithmetic

Systems of linear equations are commonly written in the form:

\[
A\mathbf x=\mathbf b.
\]

In exact algebra, we assume arithmetic operations on real numbers are performed without error. Computers, however, store numbers using a finite number of bits, so addition, subtraction, multiplication, and division typically yield approximate results. When solving linear systems on a computer, we must simultaneously consider three questions: how sensitive the problem is to data, whether the algorithm amplifies errors, and whether the computed solution is accurate enough for the intended purpose.

This lesson presents solving linear systems in **finite-precision arithmetic**, focusing on floating-point numbers, rounding errors, conditioning, Gaussian elimination with pivoting, error analysis, iterative methods, and solution verification steps.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Concepts of error and stability help bridge linear algebra with implementing reliable numerical algorithms.

## 1. Linear systems and computed solutions

For \(A\in\mathbb R^{n\times n}\), \(\mathbf x,\mathbf b\in\mathbb R^n\), we consider:

\[
\boxed{A\mathbf x=\mathbf b.}
\]

Where:

- \(A\) is the coefficient matrix.
- \(\mathbf x\) is the solution vector to find.
- \(\mathbf b\) is the right-hand side vector.

If \(A\) is invertible, the unique exact solution is:

\[
\mathbf x=A^{-1}\mathbf b.
\]

In numerical computation, we usually do not form the inverse matrix explicitly. Instead, algorithms solve the system directly and return an approximate solution \(\widehat{\mathbf x}\).

We care about the error:

\[
\mathbf e=\widehat{\mathbf x}-\mathbf x,
\]

and the relative error:

\[
\frac{\|\widehat{\mathbf x}-\mathbf x\|}{\|\mathbf x\|},
\]

when \(\mathbf x\neq\mathbf0\). The norm \(\|\cdot\|\) must be chosen and used consistently, such as the 2-norm or infinity norm.

An important point is that the solution returned by the computer does not necessarily satisfy \(A\widehat{\mathbf x}=\mathbf b\) exactly. We need to measure how much the equation is violated and understand how it relates to the solution error.

## 2. Floating-point arithmetic

Computers represent real numbers using a finite set of storable numbers. For normalized floating-point numbers, a number is commonly described by:

\[
x=(-1)^s\times m\times 2^e,
\]

where \(s\) is the sign bit, \(m\) is the significand, and \(e\) is the exponent.

Because of a finite number of bits, not every real number can be represented exactly. An operation performed on a machine usually returns a floating-point number close to the exact mathematical result.

### Rounding error model

For a basic operation \(\circ\), provided there is no overflow and it does not fall into special subnormal regions, the commonly used model is:

\[
\boxed{
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\leq u.
}
\]

Here:

- \(\operatorname{fl}\) is the result rounded to the floating-point format.
- \(\delta\) is the relative error of the operation.
- \(u\) is the **unit roundoff**, the relative error bound of a single rounding in the model under consideration.

In the IEEE 754 binary64 standard (commonly called double precision), the significand has 53 bits of precision. With round-to-nearest:

\[
u=2^{-53}\approx1.11\times10^{-16}.
\]

The machine epsilon value commonly returned by software for binary64 is the distance between 1 and the next floating-point number:

\[
\varepsilon_{\text{machine}}=2^{-52}
\approx2.22\times10^{-16}.
\]

Therefore, in round-to-nearest mode, unit roundoff equals half of machine epsilon under the above definition.

The relative model does not fully describe overflow, underflow, NaN, infinity, or subnormal numbers. When results fall outside the representable range, those cases must be checked separately.

### Example: decimal numbers not represented exactly

In finite binary, a decimal number such as \(0.1\) has an infinite repeating representation. The computer must store an approximate value. Hence the calculation:

\[
0.1+0.2
\]

can yield a floating-point result close to \(0.3\), yet exact equality comparison with the constant \(0.3\) may not behave as expected.

When checking numerical results, absolute or relative error with appropriate tolerances should be used instead of relying on exact equality comparison.

## 3. Rounding error and loss of significant digits

Each operation can introduce a small error. In a long sequence of operations, errors can accumulate or be amplified.

A noteworthy situation is **catastrophic cancellation**: two close numbers are subtracted, causing many leading digits to cancel and leaving the remainder heavily influenced by errors already present in both operands.

### Example

In exact arithmetic:

\[
10^{16}+(-10^{16}+1)=1.
\]

However, in binary64, the value \(-10^{16}+1\) may round to \(-10^{16}\), because the spacing between representable numbers near \(10^{16}\) is greater than 1. The computer then evaluates:

\[
10^{16}+(-10^{16})=0.
\]

The result differs by 1 from the exact value.

This does not mean every subtraction of two close numbers creates a large error on its own. The issue usually arises when the operands already carry prior relative errors; subtraction removes the shared significant digits and magnifies the relative impact of the remaining error.

### Consequence when solving linear systems

Gaussian elimination repeatedly updates entries by subtracting products. If a pivot is too small, the elimination multipliers can be very large. Small rounding errors in earlier steps can then be amplified considerably.

This is why system solvers require pivoting strategies and stability analysis.

## 4. Conditioning of linear systems

A problem is called **well-conditioned** if small changes in input data cause only small changes in the solution. A problem is **ill-conditioned** if a small perturbation can cause a large change in the solution.

For an invertible matrix, the condition number in a compatible norm is defined as:

\[
\boxed{
\kappa(A)=\|A\|\,\|A^{-1}\|.
}
\]

With the 2-norm:

\[
\boxed{
\kappa_2(A)=
\frac{\sigma_{\max}(A)}{\sigma_{\min}(A)},
}
\]

where \(\sigma_{\max}\) and \(\sigma_{\min}\) are the largest and smallest singular values of \(A\). If \(A\) is singular, the condition number is considered infinite.

We always have \(\kappa(A)\geq1\) for an invertible matrix. The larger the condition number, the more sensitive the system is to relative perturbations in the data.

### Example of a sensitive system

Consider:

\[
A=
\begin{bmatrix}
1&1\\
1&1+\epsilon
\end{bmatrix},
\qquad
\mathbf b=
\begin{bmatrix}
2\\2+\epsilon
\end{bmatrix},
\]

with \(\epsilon>0\) very small. The exact solution is:

\[
\mathbf x=
\begin{bmatrix}1\\1\end{bmatrix}.
\]

Suppose only the second component of \(\mathbf b\) is changed by adding \(\delta\). The new system is:

\[
\begin{cases}
x+y=2,\\
x+(1+\epsilon)y=2+\epsilon+\delta.
\end{cases}
\]

Subtracting the first equation from the second:

\[
\epsilon y=\epsilon+\delta.
\]

It follows that:

\[
y=1+\frac{\delta}{\epsilon},
\qquad
x=1-\frac{\delta}{\epsilon}.
\]

If \(\epsilon=10^{-8}\) and \(\delta=10^{-10}\), each component of the solution changes by about \(0.01\), even though the perturbation in the right-hand side has magnitude only \(10^{-10}\). The system is very sensitive because the two rows of the matrix are nearly linearly dependent.

### Meaning of the condition number

At a general level, the relative error of the solution can exceed the relative error of the data by a factor on the order of \(\kappa(A)\). The condition number describes the inherent sensitivity of the problem, independent of the specific algorithm used to solve it.

## 5. Conditioning differs from algorithm stability

Two concepts must be distinguished:

- **Conditioning:** measures how sensitive the exact solution is to data perturbations.
- **Stability:** describes whether the algorithm controls rounding errors during computation.

An ill-conditioned problem can still be solved using a stable algorithm, yet the final result may still lack many accurate digits because the data itself makes the solution sensitive.

Conversely, a well-conditioned problem can still yield poor results if the algorithm is unstable or poorly implemented.

An algorithm is called **backward stable** if the computed result can be viewed as the exact solution of a problem perturbed by only a very small amount in the input data. This is an important criterion when evaluating numerical algorithms.

## 6. Gaussian elimination in finite-precision arithmetic

Gaussian elimination transforms a linear system into an upper triangular system using row operations. For the system:

\[
A\mathbf x=\mathbf b,
\]

we use pivots to eliminate entries below the main diagonal, then solve by back substitution.

### Basic steps

At step \(k\):

1. Select the pivot in column \(k\).
2. For each row \(i>k\), compute the multiplier:

\[
m_{ik}=\frac{a_{ik}}{a_{kk}}.
\]

3. Update the row:

\[
R_i\leftarrow R_i-m_{ik}R_k.
\]

4. Repeat for the next column.

After elimination, we have an upper triangular system \(U\mathbf x=\mathbf c\). Back substitute from the last unknown upward to find the solution.

### Why are pivots important?

If \(a_{kk}\) is very small compared to the remaining entries in the column, the multiplier \(m_{ik}\) can be very large. The updates can then produce large entries, amplifying rounding error.

If the pivot is 0, division cannot be performed. Swapping rows can bring a nonzero entry into the pivot position.

## 7. Gaussian elimination with partial pivoting

**Partial pivoting** is a common strategy to reduce the risk of dividing by an excessively small pivot.

In column \(k\), select row \(p\) such that:

\[
\boxed{
|a_{pk}|=\max_{i=k,\ldots,n}|a_{ik}|.
}
\]

Then swap row \(p\) with row \(k\), and perform the elimination step.

Selecting the entry with the largest absolute value in the remaining part of the column does not guarantee small error for every problem, but generally helps avoid large multipliers and improves practical stability.

### Small pivot example

Consider:

\[
\begin{bmatrix}
10^{-20}&1\\
1&1
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}
=
\begin{bmatrix}1\\2\end{bmatrix}.
\]

If the entry \(10^{-20}\) is used as the first pivot, the elimination multiplier is:

\[
m_{21}=\frac{1}{10^{-20}}=10^{20}.
\]

A very large multiplier can make the update sensitive to rounding error.

Partial pivoting swaps the two rows to use a pivot of 1. The multiplier is then \(10^{-20}\), which has a much smaller magnitude. Elimination becomes more stable in this example.

### Partial pivoting and complete pivoting

- Partial pivoting finds the entry with the largest absolute value in the current column, then swaps rows.
- Complete pivoting finds the largest entry across the entire uneliminated submatrix, and can swap both rows and columns.

Swapping columns alters the order of variables; during back substitution, the permutation must be undone to return the solution in the original order. Complete pivoting can reduce some additional risks, but is more costly to search and less common in standard system-solving libraries.

## 8. Complexity analysis and LU decomposition

For a dense \(n\times n\) square matrix, Gaussian elimination requires arithmetic operations on the order of \(O(n^3)\). Forward and backward substitution once in triangular form require \(O(n^2)\).

One way to organize elimination is the decomposition:

\[
\boxed{PA=LU,}
\]

where:

- \(P\) is a row permutation matrix.
- \(L\) is a lower triangular matrix, typically with diagonal entries equal to 1.
- \(U\) is an upper triangular matrix.

To solve \(A\mathbf x=\mathbf b\), we solve two systems:

\[
L\mathbf y=P\mathbf b,
\qquad
U\mathbf x=\mathbf y.
\]

LU decomposition with pivoting allows reusing the same factorization when solving multiple systems that share the same matrix \(A\) but have different right-hand sides.

For symmetric positive definite matrices, Cholesky decomposition can be used:

\[
A=LL^T.
\]

Cholesky generally saves operations and memory compared to general LU, while exploiting the special structure of the matrix.

## 9. Residuals and backward error

Given an approximate solution \(\widehat{\mathbf x}\). The **residual** is defined as:

\[
\boxed{
\mathbf r=\mathbf b-A\widehat{\mathbf x}.
}
\]

If \(\mathbf r=\mathbf0\) in exact arithmetic, \(\widehat{\mathbf x}\) is a solution of the system. When evaluated in floating-point, a computed residual equal to 0 only indicates that evaluation at the precision used returned 0; hence rounding error and condition numbers must still be considered. In practice, we usually only expect the residual to be sufficiently small under an appropriate scale.

The residual norm:

\[
\|\mathbf r\|
=\|\mathbf b-A\widehat{\mathbf x}\|
\]

measures how much the equation is violated. However, a small residual does not necessarily mean the solution is close to the exact solution if \(A\) is ill-conditioned.

### Normwise backward error

A commonly used measure for normwise backward error is:

\[
\boxed{
\eta(\widehat{\mathbf x})=
\frac{\|\mathbf b-A\widehat{\mathbf x}\|}
{\|A\|\,\|\widehat{\mathbf x}\|+\|\mathbf b\|}.
}
\]

When the denominator is 0, singular cases must be handled separately. The meaning of this quantity is: it measures the small relative perturbation needed in the data \(A,\mathbf b\) for \(\widehat{\mathbf x}\) to become the exact solution of a nearby system.

If an algorithm has small backward error, the computed result can be seen as exact for a problem slightly different from the original one. To deduce the forward error of the solution, the matrix condition number must still be considered.

### Relationship between forward error and backward error

For well-conditioned systems, small backward error usually leads to small forward error. For ill-conditioned systems, a small perturbation in the data can change the solution significantly. Qualitatively:

\[
\text{relative error of the solution}
\ \text{may be on the order of}\
\kappa(A)\times\text{backward error}.
\]

This is an approximate way of viewing it, not an equality for every system. More precise quantitative bounds depend on norms, perturbation models, and problem conditions.

## 10. Example: small residual yet solution can be sensitive

Return to the matrix:

\[
A=
\begin{bmatrix}
1&1\\
1&1+\epsilon
\end{bmatrix}.
\]

The two rows nearly coincide when \(\epsilon\) is very small. The matrix is near-singular, so the condition number is large.

If the computed solution has a small residual, that shows it nearly satisfies the system. However, because \(A^{-1}\) has large magnitude as \(\epsilon\to0\), a small discrepancy in the right-hand side can still create a large discrepancy in the solution.

Therefore, when evaluating results, examine simultaneously:

- Residual or backward error.
- Condition number of the matrix.
- Accuracy of the input data.
- Required accuracy for the application.

One should not report a single residual number and conclude the solution is definitely accurate.

## 11. Iterative methods for linear systems

Instead of direct elimination, one can generate a sequence of approximate solutions:

\[
\mathbf x^{(0)},\mathbf x^{(1)},\ldots
\]

and hope that:

\[
\mathbf x^{(k)}\to\mathbf x.
\]

Iterative methods are often useful for large, sparse, or specially structured systems.

### Jacobi method

Split the matrix:

\[
A=D+L+U,
\]

where \(D\) is the diagonal part, \(L\) is the strictly lower triangular part, and \(U\) is the strictly upper triangular part (with off-diagonal entries keeping their original signs by convention).

The Jacobi method updates:

\[
\boxed{
\mathbf x^{(k+1)}
=D^{-1}\left(
\mathbf b-(L+U)\mathbf x^{(k)}
\right).
}
\]

Each new component is computed using all components from the previous iteration.

### Gauss–Seidel method

Gauss–Seidel immediately uses the newly computed values within the same iteration:

\[
\boxed{
(D+L)\mathbf x^{(k+1)}
=\mathbf b-U\mathbf x^{(k)}.
}
\]

In many problems, Gauss–Seidel can converge faster than Jacobi, though speed and convergence depend on the matrix.

### Common convergence conditions

A familiar sufficient condition for Jacobi and Gauss–Seidel to converge is that matrix \(A\) is strictly row diagonally dominant:

\[
|a_{ii}|>\sum_{j\neq i}|a_{ij}|
\quad\text{for all }i.
\]

This is a sufficient condition, not a necessary condition. For other structures, such as symmetric positive definite matrices, Gauss–Seidel also converges.

### Krylov methods

For large and sparse systems, methods such as Conjugate Gradient (CG) are commonly used for symmetric positive definite matrices; GMRES is commonly used for nonsymmetric systems. These methods require only matrix-vector multiplications, saving memory compared to storing a full dense factorization.

## 12. Stopping iterative algorithms

An iterative algorithm needs a meaningful stopping criterion. Two commonly monitored quantities are:

1. Relative residual.
2. Change between two consecutive iterations.

For example:

\[
\frac{\|\mathbf b-A\mathbf x^{(k)}\|}
{\|A\|\,\|\mathbf x^{(k)}\|+\|\mathbf b\|}
\leq\text{tol}.
\]

We can also check:

\[
\frac{\|\mathbf x^{(k+1)}-\mathbf x^{(k)}\|}
{\max(1,\|\mathbf x^{(k+1)}\|)}
\leq\text{tol}.
\]

One should not use only the change between two consecutive iterations: the sequence can change very little due to small update steps even when not yet near the solution. One must also set a maximum iteration count and detect when the residual stops decreasing.

In finite-precision arithmetic, an iterative algorithm may stop improving because rounding error creates a floor. In that case, increasing the iteration count does not necessarily make the solution better.

## 13. Iterative refinement

**Iterative refinement** is a technique to improve a solution after an approximate solution has already been obtained, often used alongside LU decomposition.

Suppose an initial solution \(\widehat{\mathbf x}_0\) is available. One refinement cycle:

1. Compute the residual:

\[
\mathbf r_k=\mathbf b-A\widehat{\mathbf x}_k.
\]

2. Solve the correction system using the same decomposition:

\[
A\mathbf d_k=\mathbf r_k.
\]

3. Update:

\[
\boxed{
\widehat{\mathbf x}_{k+1}
=\widehat{\mathbf x}_k+\mathbf d_k.
}
\]

If the residual can be computed at higher precision than that used in the factorization and correction solve, this technique can improve the solution significantly. Effectiveness depends on matrix conditioning, factorization quality, and the extra precision.

## 14. When are QR or SVD needed?

Gaussian elimination and LU are suitable for invertible square systems. However, there are problems with:

- Rectangular matrices.
- Overdetermined or underdetermined data.
- Near-singular matrices.
- A need to assess numerical rank or find least squares solutions.

In those cases, QR decomposition or SVD is usually more suitable.

### Least squares problem

For \(A\in\mathbb R^{m\times n}\), \(m\geq n\), the data may not yield an exact solution to \(A\mathbf x=\mathbf b\). We find:

\[
\boxed{
\min_{\mathbf x}\|A\mathbf x-\mathbf b\|_2.
}
\]

QR decomposes:

\[
A=QR,
\]

where the columns of \(Q\) are orthonormal and \(R\) is upper triangular. SVD decomposes:

\[
A=U\Sigma V^T.
\]

SVD reveals the singular values, helping identify directions where the matrix shrinks strongly and evaluate numerical rank. It is especially useful when the matrix is near-singular or when a pseudoinverse solution is needed.

## 15. Python implementation example

For ordinary square systems, well-tested numerical libraries are usually more reliable than writing Gaussian elimination manually. Use **numpy.linalg.solve** to solve directly, then check the residual and condition number:

~~~python
import numpy as np

A = np.array([
    [3.0, 1.0],
    [1.0, 2.0],
])
b = np.array([9.0, 8.0])

# Solve A x = b without explicitly forming inv(A).
x_hat = np.linalg.solve(A, b)

# Residual: it should be small relative to the problem scale.
r = b - A @ x_hat
denominator = np.linalg.norm(A, 2) * np.linalg.norm(x_hat, 2)
denominator += np.linalg.norm(b, 2)
relative_backward_error = np.linalg.norm(r, 2) / denominator

condition_number = np.linalg.cond(A, 2)

print("solution:", x_hat)
print("residual:", r)
print("relative backward error:", relative_backward_error)
print("condition number:", condition_number)
~~~

For this example, the exact solution is:

\[
\mathbf x=
\begin{bmatrix}2\\3\end{bmatrix}.
\]

When using floating-point numbers, printed results may differ in the last few digits due to rounding.

### Avoid computing the inverse just to solve a system

Mathematically:

\[
\mathbf x=A^{-1}\mathbf b.
\]

However, in a program, calling a matrix-inversion function and multiplying by \(\mathbf b\) is usually costlier and can be less stable than solving the system directly. Use a solver routine matched to the matrix structure.

## 16. Practical workflow for solving systems reliably

When solving \(A\mathbf x=\mathbf b\) in finite-precision arithmetic, one can proceed as follows:

1. **Check data:** matrix dimensions, non-finite values, units, and scales.
2. **Identify structure:** square or rectangular, dense or sparse, symmetric or not.
3. **Choose algorithm:** LU with pivoting for general square systems; Cholesky for symmetric positive definite matrices; QR/SVD for least squares or sensitive systems; iterative methods for large and sparse systems.
4. **Solve system:** use a numerical library with appropriate pivoting and error handling.
5. **Compute residual:** \(\mathbf r=\mathbf b-A\widehat{\mathbf x}\).
6. **Evaluate backward error:** normalize the residual by the magnitudes of \(A,\mathbf b,\widehat{\mathbf x}\).
7. **Evaluate conditioning:** estimate \(\kappa(A)\) to understand solution sensitivity.
8. **Check application constraints:** does the solution satisfy physical or domain conditions?
9. **Improve if needed:** iterative refinement, switch method, or increase arithmetic precision.
10. **Report limitations:** record tolerances, norm used, and convergence status.

## 17. Common mistakes

- **Treating floating-point numbers as exact real numbers:** every operation can round.
- **Equating machine epsilon with unit roundoff:** two related quantities with different definitions.
- **Using an overly small pivot:** large multipliers can amplify errors.
- **Ignoring conditioning:** a solution with a small residual can still be sensitive to data noise.
- **Confusing conditioning with stability:** one is a property of the problem, the other of the algorithm.
- **Checking only the absolute residual:** consider scale and relative residual or backward error.
- **Computing \(A^{-1}\) to solve a system:** use a direct solver routine instead.
- **Using general LU on specially structured matrices without consideration:** Cholesky, QR, or iterative methods may be more suitable.
- **Stopping an iterative method just because two consecutive iterates are close:** monitor the residual and maximum iteration count.
- **Increasing iterations indefinitely:** rounding error can create a floor, preventing the residual from decreasing further.
- **Forgetting column permutations in complete pivoting:** variable order must be restored.
- **Assuming a numerical solution is automatically globally accurate:** always check assumptions, residuals, and problem structure.

## 18. Self-check exercises

**Exercise 1.** Explain why computers cannot represent every real number exactly.

**Exercise 2.** In the model \(\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta)\), what are the meanings of \(u\) and \(\delta\)?

**Exercise 3.** Distinguish between machine epsilon of binary64 and unit roundoff in round-to-nearest mode.

**Exercise 4.** Why can a very small pivot cause difficulties for Gaussian elimination?

**Exercise 5.** State the partial pivoting strategy.

**Exercise 6.** Distinguish between problem conditioning and algorithm stability.

**Exercise 7.** Given an approximate solution \(\widehat{\mathbf x}\), write the residual formula for the system \(A\mathbf x=\mathbf b\).

**Exercise 8.** Why does a small residual not always guarantee a small solution error?

**Exercise 9.** Write the three basic steps of iterative refinement.

**Exercise 10.** When might QR or SVD be more suitable than LU?

### Suggested answers

1. Computers have only finitely many bits to store numbers, so only a finite set of values can be represented; many real numbers must be rounded.
2. \(\delta\) is the relative error of an operation; \(u\) is the upper bound on the magnitude of relative error in the rounding model under consideration.
3. For binary64 with round-to-nearest, machine epsilon is \(2^{-52}\), while unit roundoff is \(2^{-53}\).
4. Dividing by a small pivot can produce very large elimination multipliers, amplifying rounding error.
5. In each column, select the entry with the largest absolute value among the uneliminated rows of that column, swap that row into the pivot position, and then eliminate.
6. Conditioning describes the inherent sensitivity of the solution to data; stability describes how the algorithm controls rounding errors.
7. \(\mathbf r=\mathbf b-A\widehat{\mathbf x}\).
8. If the matrix has a large condition number, small perturbations in the data or residual can still correspond to large changes in the solution.
9. Compute residual \(\mathbf r_k=\mathbf b-A\widehat{\mathbf x}_k\); solve \(A\mathbf d_k=\mathbf r_k\); update \(\widehat{\mathbf x}_{k+1}=\widehat{\mathbf x}_k+\mathbf d_k\).
10. QR is suitable for rectangular systems and least squares; SVD is useful when assessing numerical rank, near-singular matrices, or pseudoinverse solutions.

## Conclusion

Solving linear systems in finite-precision arithmetic requires understanding both rounding error and problem sensitivity. Floating-point numbers represent only finitely many values, so operations can accumulate or amplify errors. The condition number \(\kappa(A)\) describes solution sensitivity; pivoting, LU decomposition, and stable algorithms help control errors arising during solving. Residuals and backward error measure how well the system is satisfied, while QR, SVD, iterative methods, and iterative refinement expand options for systems with different structures. A reliable result should be evaluated alongside the residual, matrix conditioning, tolerances, and practical application requirements.

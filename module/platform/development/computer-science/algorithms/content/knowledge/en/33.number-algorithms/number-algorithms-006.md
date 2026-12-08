# Matrix Factorization for Solving Multiple Related Linear Systems

**Matrix factorization** (*matrix decomposition*) is the technique of expressing a matrix \(A\) as a product of matrices with special structure so that subsequent operations are easier to perform. A core application in **numerical algorithms** is solving **multiple linear systems sharing the same coefficient matrix**:

\[
\boxed{A x^{(1)}=b^{(1)},\quad A x^{(2)}=b^{(2)},\ \ldots,\ A x^{(k)}=b^{(k)}.}
\]

When \(A\) remains unchanged while only the right-hand side \(b\) varies, running full Gaussian elimination from scratch for each system repeats the most expensive work. Instead, we **factor A once**, then solve triangular systems for each right-hand side.

The primary method in this lesson is **LU factorization with partial pivoting**:

\[
\boxed{P A=L U.}
\]

Where:

- \(P\): row permutation matrix, recording row swaps made to select pivots;
- \(L\): **lower triangular** matrix with 1s on the diagonal;
- \(U\): **upper triangular** matrix.

Once \(P,L,U\) are computed, solving \(Ax=b\) requires only:

\[
\boxed{L y=P b,\qquad U x=y.}
\]

These two triangular substitutions cost **O(n²)** per right-hand side, whereas factoring an \(n\times n\) dense matrix costs **O(n³)**. For k right-hand sides, the general cost is:

\[
\boxed{O(n^3+k n^2)}
\]

instead of roughly \(O(k n^3)\) if eliminating from scratch each time. This lesson also distinguishes when to use **Cholesky**, **QR**, or **SVD**; how to check solutions via **residual**, handle singular/near-singular matrices, understand threshold limitations, and use **Java 17+** to solve multiple right-hand sides in a verifiable way.

## 1. Problem: One A, Many b

A linear system has the form:

\[
Ax=b,
\]

with \(A\in\mathbb R^{n\times n}\), \(x\in\mathbb R^n\), \(b\in\mathbb R^n\).

Given an example:

\[
A=
\begin{bmatrix}
2&1&1\\
4&-6&0\\
-2&7&2
\end{bmatrix}.
\]

We want to solve three systems in turn:

\[
Ax^{(1)}=
\begin{bmatrix}5\\-2\\9\end{bmatrix},\quad
Ax^{(2)}=
\begin{bmatrix}6\\14\\-5\end{bmatrix},\quad
Ax^{(3)}=
\begin{bmatrix}5\\24\\-18\end{bmatrix}.
\]

The exact solutions are:

\[
x^{(1)}=\begin{bmatrix}1\\1\\2\end{bmatrix},\quad
x^{(2)}=\begin{bmatrix}2\\-1\\3\end{bmatrix},\quad
x^{(3)}=\begin{bmatrix}3\\-2\\1\end{bmatrix}.
\]

We can verify by direct multiplication, for instance:

\[
A\begin{bmatrix}1\\1\\2\end{bmatrix}
=\begin{bmatrix}
2+1+2\\4-6+0\\-2+7+4
\end{bmatrix}
=\begin{bmatrix}5\\-2\\9\end{bmatrix}.
\]

Key observation: **A is identical across all three systems**. Transformations depending solely on A can be saved and reused.

### Multi-RHS Matrix Form

Stack the right-hand sides as **columns** of a matrix:

\[
B=[b^{(1)}\ b^{(2)}\ b^{(3)}]
=\begin{bmatrix}
5&6&5\\
-2&14&24\\
9&-5&-18
\end{bmatrix}.
\]

Stack the corresponding solutions into \(X=[x^{(1)}\ x^{(2)}\ x^{(3)}]\). The entire requirement becomes:

\[
\boxed{A X=B.}
\]

Result:

\[
X=
\begin{bmatrix}
1&2&3\\
1&-1&-2\\
2&3&1
\end{bmatrix}.
\]

**Data dimension convention:** for an \(n\times k\) matrix B, **column j is one right-hand side**. If stored in Java as `double[][] b`, entry `b[i][j]` is coordinate i of right-hand side j. It is very easy to accidentally treat each **row** as a right-hand side and solve the wrong problem.

## 2. Why Not Run Gaussian Elimination from Scratch Each Time?

Standard **Gaussian elimination** reduces the augmented matrix \([A|b]\) to triangular form and back-substitutes. For a dense n×n system, forward elimination takes O(n³) operations, while back substitution takes O(n²).

If there are k right-hand sides and each time we rebuild \([A|b^{(j)}]\) and re-eliminate A's entries, we repeat the O(n³) work k times:

\[
\boxed{T_{\text{re-eliminate}}=O(k n^3).}
\]

When A is fixed, however, the elimination multipliers and row swaps **depend only on A**, not on b. LU factorization saves that information. Cost:

- Factor once: O(n³).
- Per right-hand side: permute b, forward substitution, and back substitution, totaling O(n²).
- k right-hand sides: O(kn²).

Therefore:

\[
\boxed{T_{\text{reuse LU}}=O(n^3+k n^2).}
\]

### Where Are the Savings When k Is Large?

If n=1000 and k=100, re-eliminating from scratch takes on the order of 100 passes of O(n³). LU factorization performs **one** O(n³) pass followed by 100 passes of O(n²).

This is an **asymptotic cost** comparison, not a fixed wall-clock guarantee: actual performance depends on caches, multithreading, BLAS/LAPACK libraries, dense/sparse matrix structure, and blocked multi-RHS solves.

When there is only **one** right-hand side, LU is still a sound solver, though **reuse** is no longer the primary motivation. When A changes, generally **you cannot reuse the old LU factorization as-is**.

## 3. Triangular Matrices and Substitution

Before studying LU, it helps to see why triangular systems are easy to solve.

### Lower Triangular Matrix

Example:

\[
L=
\begin{bmatrix}
1&0&0\\
\ell_{21}&1&0\\
\ell_{31}&\ell_{32}&1
\end{bmatrix}.
\]

To solve \(Ly=c\), compute y from top to bottom (**forward substitution**):

\[
\boxed{
y_i=\frac{c_i-\sum_{j=0}^{i-1}L_{ij}y_j}{L_{ii}}.
}
\]

When L has 1s on the diagonal as in standard LU, the denominator \(L_{ii}=1\), requiring only:

\[
\boxed{y_i=c_i-\sum_{j<i}L_{ij}y_j.}
\]

Each row i sums over i previous elements; total additions/multiplications over n rows is **O(n²)**.

### Upper Triangular Matrix

Example:

\[
U=
\begin{bmatrix}
u_{11}&u_{12}&u_{13}\\
0&u_{22}&u_{23}\\
0&0&u_{33}
\end{bmatrix}.
\]

Solve \(Ux=y\) from bottom to top (**back substitution**):

\[
\boxed{
x_i=\frac{y_i-\sum_{j=i+1}^{n-1}U_{ij}x_j}{U_{ii}}.
}
\]

Total time is also **O(n²)**. Each \(U_{ii}\) must be sufficiently nonzero under the method's numerical criteria, or division is unsafe.

### Role in LU

LU converts one general linear solve into **two triangular solves**. The heavy work lies in constructing L and U; subsequent systems are solved with cheaper operations.

## 4. Basic LU Without Row Swaps

In Gaussian elimination, to eliminate \(A_{ik}\) below pivot \(A_{kk}\), we compute the **multiplier**:

\[
m_{ik}=\frac{A_{ik}}{A_{kk}}
\]

and update trailing entries of row i:

\[
A_{ij}\leftarrow A_{ij}-m_{ik}A_{kj},\qquad j>k.
\]

At the end, what remains on and above the diagonal is **U**. The multipliers \(m_{ik}\) stored below the diagonal form **L** with unit diagonal.

In theory, we have:

\[
A=LU
\]

when all pivots without row swaps are valid.

However, for example:

\[
A=\begin{bmatrix}0&2\\1&3\end{bmatrix}
\]

is **invertible** since its determinant is -2, yet the first pivot \(A_{00}=0\). We cannot divide by 0 merely because row swaps are disallowed.

Even when a pivot is nonzero but tiny, dividing by it creates huge multipliers, amplifying floating-point error. Hence **pivoting** is needed in practice.

## 5. Partial Pivoting: Why P A = L U?

**Partial pivoting** in column k picks among rows i≥k a row with:

\[
\boxed{
r=\operatorname*{arg\,max}_{i=k,\ldots,n-1}|A_{ik}^{\text{current}}|.
}
\]

If r≠k, swap row r with row k. Row swaps are represented by a **permutation matrix P**.

After elimination, the exact identity is:

\[
\boxed{PA=LU}
\]

and **not** always A=LU.

### Meaning of Matrix P

P is a matrix obtained by permuting the rows of the identity matrix. It only changes row order, preserving the meaning of the linear system provided the right-hand side is permuted **identically**.

If:

\[
P=\begin{bmatrix}
0&1&0\\
1&0&0\\
0&0&1
\end{bmatrix},
\]

then \(PA\) places old row 1 into new row 0, old row 0 into new row 1, and leaves old row 2 unchanged.

To solve:

\[
Ax=b,
\]

multiply both sides by P:

\[
PAx=Pb.
\]

Since \(PA=LU\):

\[
LUx=Pb.
\]

Setting \(Ux=y\), we obtain **two solve steps**:

\[
\boxed{Ly=Pb,\qquad Ux=y.}
\]

**Common mistake:** applying the permutation to A during factorization while forgetting to permute b during solve. Then the returned vector solves a **different system**.

## 6. Concrete LU Example with Pivoting

Revisit:

\[
A=
\begin{bmatrix}
2&1&1\\
4&-6&0\\
-2&7&2
\end{bmatrix}.
\]

In column 0, magnitudes are 2,4,2. The largest pivot is in **row 1** (0-indexed), so swap rows 0 and 1.

After swapping:

\[
PA=
\begin{bmatrix}
4&-6&0\\
2&1&1\\
-2&7&2
\end{bmatrix}.
\]

Eliminate below pivot 4:

\[
m_{10}=2/4=0.5,\qquad
m_{20}=-2/4=-0.5.
\]

Remaining rows in U:

~~~text
[4, -6, 0]
[0,  4, 1]
[0,  4, 2]
~~~

In column 1, both candidate entries have magnitude 4; the lesson's policy picks the **first row** on a tie. No row swap needed. We have:

\[
m_{21}=4/4=1.
\]

Subtracting once from the pivot row leaves \([0,0,1]\) in the last row. Result:

\[
\boxed{
L=
\begin{bmatrix}
1&0&0\\
0.5&1&0\\
-0.5&1&1
\end{bmatrix},
\qquad
U=
\begin{bmatrix}
4&-6&0\\
0&4&1\\
0&0&1
\end{bmatrix}.
}
\]

Matrix P swaps the first two rows:

\[
P=
\begin{bmatrix}
0&1&0\\
1&0&0\\
0&0&1
\end{bmatrix}.
\]

Verification:

\[
LU=
\begin{bmatrix}
4&-6&0\\
2&1&1\\
-2&7&2
\end{bmatrix}
=PA.
\]

This is a very important independent check of the **factorization phase**, before even considering solution x.

### Permutation as an Array

We do not need to store an \(n^2\)-entry matrix P, since P only permutes rows. We store:

~~~text
pivot = [1,0,2]
~~~

meaning **row i in PA comes from original row pivot[i] of A**. When solving:

~~~text
c[i] = b[pivot[i]]
~~~

we get \(c=Pb\).

## 7. Solving the First System by Hand via Two Substitutions

Given right-hand side:

\[
b^{(1)}=\begin{bmatrix}5\\-2\\9\end{bmatrix},
\]

permutation array `pivot=[1,0,2]` gives:

\[
Pb^{(1)}
=\begin{bmatrix}-2\\5\\9\end{bmatrix}.
\]

Solve \(Ly=Pb\):

\[
y_0=-2.
\]

\[
y_1=5-0.5(-2)=6.
\]

\[
y_2=9-(-0.5)(-2)-1(6)=9-1-6=2.
\]

Thus:

\[
\boxed{y=(-2,6,2)^T.}
\]

Solve \(Ux=y\) bottom-up:

\[
x_2=2/1=2,
\]

\[
x_1=(6-1\cdot2)/4=1,
\]

\[
x_0=(-2-(-6)\cdot1)/4=1.
\]

Solution:

\[
\boxed{x^{(1)}=(1,1,2)^T.}
\]

**L and U do not change** when replacing \(b^{(1)}\) with \(b^{(2)}\) or \(b^{(3)}\). Only \(Pb\), forward substitution, and back substitution are recomputed.

## 8. Multiple Right-Hand Sides as A X = B

Suppose B has k columns:

\[
B=
\begin{bmatrix}
|&|&&|\\
b^{(1)}&b^{(2)}&\cdots&b^{(k)}\\
|&|&&|
\end{bmatrix}.
\]

Using the same \(PA=LU\) factorization, solve:

\[
\boxed{LY=PB,\qquad UX=Y.}
\]

Each column of Y and X is one triangular solve. Two implementation approaches:

**Simple approach:** call `solve(double[] b)` for each column of B, then assemble solutions into columns of X. Costs O(kn²), easy to test and avoids index confusion.

**Blocked optimized approach:** use BLAS level-3 operations across multiple columns of B simultaneously, reducing overhead and utilizing cache better on large matrices. Asymptotically still O(kn²), though wall-clock constants can be substantially faster.

In the Java demo code, `solveColumns` uses **calling solve per column** to illustrate behavior clearly. We do not refactor A when moving from one column to the next.

### Result for the Three-RHS Example

\[
B=
\begin{bmatrix}
5&6&5\\
-2&14&24\\
9&-5&-18
\end{bmatrix}
\Longrightarrow
X=
\begin{bmatrix}
1&2&3\\
1&-1&-2\\
2&3&1
\end{bmatrix}.
\]

Column 0 of X is solution x^(1); column 1 is x^(2); column 2 is x^(3).

## 9. Pseudocode: LU Factorization with Partial Pivoting

The pseudocode below factors a **copy of A**, leaving input A intact. Entries of L and U are stored together in one array `lu`:

- `lu[i][j]` for i>j stores subdiagonal entries of L.
- `lu[i][i]` and i<j store entries of U.
- The unit diagonal of L is **implicit**, not stored explicitly.

~~~text
factor(A):
    require A is n x n, n >= 1
    lu = deepCopy(A)
    pivot = [0,1,...,n-1]

    for k = 0..n-1:
        r = index of maximum abs(lu[i][k]), i >= k

        if abs(lu[r][k]) <= pivotThreshold:
            reject singular/near-singular under chosen policy

        if r != k:
            swap entire rows lu[k], lu[r]
            swap pivot[k], pivot[r]

        for i = k+1 .. n-1:
            lu[i][k] /= lu[k][k]       // L multiplier

            for j = k+1 .. n-1:
                lu[i][j] -= lu[i][k] * lu[k][j]

    return lu, pivot
~~~

### Must Swap **Entire Rows**, Including Stored L Multipliers

When k>0, columns prior to k in `lu` already hold L multipliers. When pivoting swaps two rows, you must swap **entire rows** in `lu`, not just columns from k onward.

Why? When permuting the current row, previously recorded L multipliers belong to that row and must move with it; swapping only the U part while leaving L in old rows breaks \(PA=LU\).

Separate L and U arrays can also work, provided previously built columns of L are permuted properly. In-place packed storage is compact and standard.

### Tie-Breaking Policy for Equal Pivots

To stay deterministic, the example picks the **first index** achieving maximum magnitude: the max-finding loop updates `r` only on **strictly greater** magnitude, not on ties. Other tie-breaking policies still yield valid factorizations, though the pivot array and entries in L/U may differ.

## 10. Pseudocode: Solving One RHS from Existing LU

Given `lu` and `pivot`:

~~~text
solve(b):
    require b.length = n

    // Forward substitution: L*y = P*b
    for i = 0..n-1:
        sum = b[pivot[i]]
        for j = 0..i-1:
            sum -= lu[i][j] * y[j]
        y[i] = sum

    // Back substitution: U*x = y
    for i = n-1 .. 0:
        sum = y[i]
        for j = i+1..n-1:
            sum -= lu[i][j] * x[j]
        x[i] = sum / lu[i][i]

    return x
~~~

L needs no diagonal division because all \(L_{ii}=1\). U must divide by \(U_{ii}\).

If a matrix has n=1000, storing dense L/U alone takes O(n²) numbers. Each RHS allocates only two length-n vectors y,x and runs in O(n²), instead of re-eliminating the entire matrix.

## 11. Java 17+: Implementing LU with Pivoting and Multiple RHS

The program **MultipleRightHandSidesLU.java** below:

1. Validates A is a nonempty square matrix with all finite entries.
2. Computes the infinity norm of A and a configurable **relative pivot threshold**.
3. Factors `P*A=L*U` with **partial pivoting**; stores `lu[][]`, `pivot[]`, and swap count.
4. Solves individually via `solve(b)` and batch-solves an RHS matrix via `solveColumns(B)`, **without refactoring A**.
5. Prints L/U for illustration, computes determinant from pivots and U's diagonal, and computes residual \(\|Ax-b\|_\infty\).
6. Rejects singular matrices or pivots below the chosen threshold, instead of dividing by 0 or silently producing NaN.
7. Verifies against planted solutions, cross-checks against an **independent Gauss–Jordan solver** on small systems, and checks \(PA\approx LU\).
8. Uses `Locale.US` for consistent decimal-point printing.

**Note:** the code below uses `double` and serves as a numerical-algorithm example, not a speed-tuned library or certified error solver for arbitrary matrices. The pivot threshold is a **practical policy**, not an absolute algebraic rank test.

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.StringJoiner;

public class MultipleRightHandSidesLU {

    static final class LU {
        private final double[][] lu;
        private final int[] pivot;
        private final int swaps;
        private final double pivotThreshold;

        private LU(
            double[][] lu, int[] pivot, int swaps, double threshold
        ) {
            this.lu = lu;
            this.pivot = pivot;
            this.swaps = swaps;
            this.pivotThreshold = threshold;
        }

        static LU factor(double[][] matrix, double relTolerance) {
            Objects.requireNonNull(matrix, "matrix");
            if (!Double.isFinite(relTolerance) || relTolerance < 0) {
                throw new IllegalArgumentException(
                    "relative tolerance must be finite and nonnegative"
                );
            }

            int n = matrix.length;
            if (n == 0) {
                throw new IllegalArgumentException(
                    "matrix must be nonempty and square"
                );
            }

            double[][] a = new double[n][n];
            double infinityNorm = 0.0;

            for (int i = 0; i < n; i++) {
                if (matrix[i] == null || matrix[i].length != n) {
                    throw new IllegalArgumentException(
                        "matrix must be nonempty and square"
                    );
                }

                double rowSum = 0.0;
                for (int j = 0; j < n; j++) {
                    double value = matrix[i][j];
                    if (!Double.isFinite(value)) {
                        throw new IllegalArgumentException(
                            "matrix must contain finite numbers"
                        );
                    }
                    a[i][j] = value;
                    rowSum += Math.abs(value);
                }
                infinityNorm = Math.max(infinityNorm, rowSum);
            }

            if (!Double.isFinite(infinityNorm)) {
                throw new IllegalArgumentException(
                    "matrix infinity norm overflow"
                );
            }

            double threshold = relTolerance * infinityNorm;
            int[] pivot = new int[n];
            for (int i = 0; i < n; i++) {
                pivot[i] = i;
            }
            int swaps = 0;

            for (int k = 0; k < n; k++) {
                int best = k;
                for (int i = k + 1; i < n; i++) {
                    if (Math.abs(a[i][k]) > Math.abs(a[best][k])) {
                        best = i;
                    }
                }

                double absPivot = Math.abs(a[best][k]);
                if (!Double.isFinite(absPivot)
                        || !(absPivot > threshold)) {
                    throw new IllegalArgumentException(
                        "matrix is singular or near-singular "
                            + "for chosen tolerance"
                    );
                }

                if (best != k) {
                    double[] tempRow = a[k];
                    a[k] = a[best];
                    a[best] = tempRow;

                    int tempIndex = pivot[k];
                    pivot[k] = pivot[best];
                    pivot[best] = tempIndex;
                    swaps++;
                }

                for (int i = k + 1; i < n; i++) {
                    a[i][k] /= a[k][k];

                    for (int j = k + 1; j < n; j++) {
                        a[i][j] -= a[i][k] * a[k][j];
                        if (!Double.isFinite(a[i][j])) {
                            throw new ArithmeticException(
                                "non-finite elimination result"
                            );
                        }
                    }
                }
            }

            return new LU(a, pivot, swaps, threshold);
        }

        int[] rowPermutation() {
            return pivot.clone();
        }

        int swapCount() {
            return swaps;
        }

        double[][] lower() {
            int n = lu.length;
            double[][] out = new double[n][n];
            for (int i = 0; i < n; i++) {
                out[i][i] = 1.0;
                for (int j = 0; j < i; j++) {
                    out[i][j] = lu[i][j];
                }
            }
            return out;
        }

        double[][] upper() {
            int n = lu.length;
            double[][] out = new double[n][n];
            for (int i = 0; i < n; i++) {
                for (int j = i; j < n; j++) {
                    out[i][j] = lu[i][j];
                }
            }
            return out;
        }

        // Useful for illustration; can overflow/underflow for large n.
        double determinant() {
            double result = (swaps % 2 == 0) ? 1.0 : -1.0;
            for (int i = 0; i < lu.length; i++) {
                result *= lu[i][i];
            }
            return result;
        }

        // Solve A*x=b using the stored P*A=L*U.
        double[] solve(double[] rhs) {
            Objects.requireNonNull(rhs, "rhs");
            int n = lu.length;
            if (rhs.length != n) {
                throw new IllegalArgumentException(
                    "right-hand side length must equal matrix size"
                );
            }

            for (double value : rhs) {
                if (!Double.isFinite(value)) {
                    throw new IllegalArgumentException(
                        "right-hand side must contain finite numbers"
                    );
                }
            }

            // Forward substitution: L*y=P*b, diag(L)=1.
            double[] y = new double[n];
            for (int i = 0; i < n; i++) {
                double sum = rhs[pivot[i]];
                for (int j = 0; j < i; j++) {
                    sum -= lu[i][j] * y[j];
                }
                if (!Double.isFinite(sum)) {
                    throw new ArithmeticException(
                        "non-finite forward substitution result"
                    );
                }
                y[i] = sum;
            }

            // Backward substitution: U*x=y.
            double[] x = new double[n];
            for (int i = n - 1; i >= 0; i--) {
                double sum = y[i];
                for (int j = i + 1; j < n; j++) {
                    sum -= lu[i][j] * x[j];
                }
                x[i] = sum / lu[i][i];
                if (!Double.isFinite(x[i])) {
                    throw new ArithmeticException(
                        "non-finite backward substitution result"
                    );
                }
            }
            return x;
        }

        // B is n-by-k: each COLUMN is one RHS.
        double[][] solveColumns(double[][] b) {
            Objects.requireNonNull(b, "b");
            int n = lu.length;
            if (b.length != n || b[0] == null) {
                throw new IllegalArgumentException(
                    "right-hand-side matrix must have n rows"
                );
            }

            int k = b[0].length;
            for (int i = 0; i < n; i++) {
                if (b[i] == null || b[i].length != k) {
                    throw new IllegalArgumentException(
                        "right-hand-side matrix is ragged"
                    );
                }
            }

            double[][] result = new double[n][k];
            for (int col = 0; col < k; col++) {
                double[] rhs = new double[n];
                for (int i = 0; i < n; i++) {
                    rhs[i] = b[i][col];
                }

                double[] solution = solve(rhs);
                for (int i = 0; i < n; i++) {
                    result[i][col] = solution[i];
                }
            }
            return result;
        }
    }

    static String formatVector(double[] values) {
        StringJoiner join = new StringJoiner(", ", "[", "]");
        for (double value : values) {
            join.add(String.format(Locale.US, "%.6f", value));
        }
        return join.toString();
    }

    static String formatMatrix(double[][] matrix) {
        StringJoiner join = new StringJoiner(", ", "[", "]");
        for (double[] row : matrix) {
            join.add(formatVector(row));
        }
        return join.toString();
    }

    static double[] multiply(double[][] a, double[] x) {
        double[] out = new double[a.length];
        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < x.length; j++) {
                out[i] += a[i][j] * x[j];
            }
        }
        return out;
    }

    static double maxResidual(
        double[][] a, double[] x, double[] b
    ) {
        double[] product = multiply(a, x);
        double norm = 0.0;
        for (int i = 0; i < b.length; i++) {
            norm = Math.max(norm, Math.abs(product[i] - b[i]));
        }
        return norm;
    }

    static void assertClose(double found, double expected) {
        if (!Double.isFinite(found)
                || Math.abs(found - expected) > 1e-8) {
            throw new AssertionError(
                "expected " + expected + " but found " + found
            );
        }
    }

    // Independent Gauss-Jordan oracle on small invertible systems.
    static double[] gaussJordanOracle(
        double[][] a, double[] b
    ) {
        int n = a.length;
        double[][] aug = new double[n][n + 1];

        for (int i = 0; i < n; i++) {
            System.arraycopy(a[i], 0, aug[i], 0, n);
            aug[i][n] = b[i];
        }

        for (int col = 0; col < n; col++) {
            int best = col;
            for (int row = col + 1; row < n; row++) {
                if (Math.abs(aug[row][col])
                        > Math.abs(aug[best][col])) {
                    best = row;
                }
            }

            if (Math.abs(aug[best][col]) < 1e-14) {
                throw new AssertionError(
                    "random oracle matrix unexpectedly singular"
                );
            }

            double[] temp = aug[col];
            aug[col] = aug[best];
            aug[best] = temp;

            double value = aug[col][col];
            for (int j = col; j <= n; j++) {
                aug[col][j] /= value;
            }

            for (int row = 0; row < n; row++) {
                if (row == col) {
                    continue;
                }
                double factor = aug[row][col];
                for (int j = col; j <= n; j++) {
                    aug[row][j] -= factor * aug[col][j];
                }
            }
        }

        double[] result = new double[n];
        for (int i = 0; i < n; i++) {
            result[i] = aug[i][n];
        }
        return result;
    }

    // Verify the identity P*A = L*U.
    static void verifyFactors(double[][] a, LU factor) {
        double[][] l = factor.lower();
        double[][] u = factor.upper();
        int[] p = factor.rowPermutation();

        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < a.length; j++) {
                double product = 0.0;
                for (int t = 0; t < a.length; t++) {
                    product += l[i][t] * u[t][j];
                }
                assertClose(product, a[p[i]][j]);
            }
        }
    }

    static void verifyRandomSystems() {
        Random random = new Random(2026L);
        int cases = 240;

        for (int test = 0; test < cases; test++) {
            int n = 1 + random.nextInt(6);
            double[][] a = new double[n][n];

            // Strictly diagonally dominant test matrices.
            for (int i = 0; i < n; i++) {
                for (int j = 0; j < n; j++) {
                    a[i][j] = random.nextInt(9) - 4;
                }
                a[i][i] += 10.0 * n;
            }

            LU factor = LU.factor(a, 1e-12);
            verifyFactors(a, factor);

            int columns = 1 + random.nextInt(4);
            double[][] b = new double[n][columns];
            double[][] expectedX = new double[n][columns];

            for (int col = 0; col < columns; col++) {
                double[] knownX = new double[n];
                for (int i = 0; i < n; i++) {
                    knownX[i] = random.nextInt(7) - 3;
                }

                double[] rhs = multiply(a, knownX);
                double[] solved = factor.solve(rhs);
                double[] independent = gaussJordanOracle(a, rhs);

                for (int i = 0; i < n; i++) {
                    b[i][col] = rhs[i];
                    expectedX[i][col] = knownX[i];
                    assertClose(solved[i], knownX[i]);
                    assertClose(solved[i], independent[i]);
                }
                assertClose(maxResidual(a, solved, rhs), 0.0);
            }

            double[][] batch = factor.solveColumns(b);
            for (int i = 0; i < n; i++) {
                for (int col = 0; col < columns; col++) {
                    assertClose(batch[i][col], expectedX[i][col]);
                }
            }
        }

        System.out.println(
            "Random known-solution and Gauss-Jordan checks: PASS ("
            + cases + " matrices)"
        );
    }

    public static void main(String[] args) {
        double[][] a = {
            {2, 1, 1},
            {4, -6, 0},
            {-2, 7, 2}
        };
        double[] b1 = {5, -2, 9};
        double[] b2 = {6, 14, -5};
        double[] b3 = {5, 24, -18};

        LU factor = LU.factor(a, 1e-12);
        System.out.println(
            "row permutation: "
            + Arrays.toString(factor.rowPermutation())
        );
        System.out.println("row swaps: " + factor.swapCount());
        System.out.println("L: " + formatMatrix(factor.lower()));
        System.out.println("U: " + formatMatrix(factor.upper()));
        System.out.println(
            "det(A): "
            + String.format(Locale.US, "%.6f", factor.determinant())
        );

        double[] x1 = factor.solve(b1);
        double[] x2 = factor.solve(b2);
        double[] x3 = factor.solve(b3);

        System.out.println("x1: " + formatVector(x1));
        System.out.println("x2: " + formatVector(x2));
        System.out.println("x3: " + formatVector(x3));

        // Each column of B is a separate right-hand side.
        double[][] bColumns = {
            {5, 6, 5},
            {-2, 14, 24},
            {9, -5, -18}
        };
        System.out.println(
            "X (solutions by column): "
            + formatMatrix(factor.solveColumns(bColumns))
        );
        System.out.println(
            "residual infinity norm for b1: "
            + String.format(
                Locale.US, "%.6f", maxResidual(a, x1, b1)
            )
        );

        double[][] spd = {
            {4, 1},
            {1, 3}
        };
        System.out.println(
            "SPD example x: "
            + formatVector(
                LU.factor(spd, 1e-12).solve(new double[] {1, 2})
            )
        );

        try {
            LU.factor(
                new double[][] {{1, 2}, {2, 4}}, 1e-12
            );
        } catch (IllegalArgumentException ex) {
            System.out.println(
                "Singular matrix rejected: " + ex.getMessage()
            );
        }

        verifyFactors(a, factor);
        verifyRandomSystems();
    }
}
~~~

**Compile and run** with JDK 17 or later, saved as `MultipleRightHandSidesLU.java`:

~~~bash
javac -encoding UTF-8 MultipleRightHandSidesLU.java
java MultipleRightHandSidesLU
~~~

**Exact expected stdout:**

~~~text
row permutation: [1, 0, 2]
row swaps: 1
L: [[1.000000, 0.000000, 0.000000], [0.500000, 1.000000, 0.000000], [-0.500000, 1.000000, 1.000000]]
U: [[4.000000, -6.000000, 0.000000], [0.000000, 4.000000, 1.000000], [0.000000, 0.000000, 1.000000]]
det(A): -16.000000
x1: [1.000000, 1.000000, 2.000000]
x2: [2.000000, -1.000000, 3.000000]
x3: [3.000000, -2.000000, 1.000000]
X (solutions by column): [[1.000000, 2.000000, 3.000000], [1.000000, -1.000000, -2.000000], [2.000000, 3.000000, 1.000000]]
residual infinity norm for b1: 0.000000
SPD example x: [0.090909, 0.636364]
Singular matrix rejected: matrix is singular or near-singular for chosen tolerance
Random known-solution and Gauss-Jordan checks: PASS (240 matrices)
~~~

### Program Design Analysis

**Preserving original A:** `LU.factor` **deep-copies** rows of A into `lu`, never mutating the input A. This allows checking \(Ax-b\) against the real matrix, avoiding confusing factored A with original A.

**Single lu array:** subdiagonal entries store L multipliers, diagonal and superdiagonal store U. Separate L/U matrices are reconstructed only for printing and verification; solving multiple systems does not recreate them.

**Row permutation:** `pivot[i]` is the original row index sitting at position i after swaps. In solve, `rhs[pivot[i]]` forms \(Pb\).

**Reuse:** one `LU` object is created via `factor(a,1e-12)` and reused successively for b1,b2,b3, as well as solving all of B via `solveColumns`.

**Multiple RHS:** `solveColumns` accepts an n-row × k-column B, treating each **column** as a b vector. Result X is also n rows × k columns. Input B is not overwritten.

**Arithmetic validation:** before factoring, code rejects NaN, Infinity, and non-square sizes. During elimination or substitution, if any step produces a non-finite number, it throws rather than silently printing unreliable numbers.

**Pivot threshold:** code computes `threshold = relTolerance * ||A||∞`; if the largest remaining pivot does not exceed threshold, it rejects. This is a **policy** to catch singular/near-singular cases; a matrix can still be mathematically invertible yet rejected if severely ill-conditioned or badly scaled.

**Residual:** `maxResidual(a,x1,b1)` takes the infinity norm of \(Ax-b\) against original A. The integer example above happens to have 0 residual in double arithmetic; this **does not mean every solution of every matrix is exact**.

**Independent oracle:** 240 random matrices are built **strictly diagonally dominant** to ensure unique solutions. The program picks known solution vectors, computes b=A·x, solves via LU, compares solutions, cross-checks against **Gauss–Jordan**, and verifies \(PA\approx LU\).

## 12. Detailed Complexity

Let A be dense n×n and B have k columns.

**LU factorization with partial pivoting:**

- At step k, find max pivot in O(n−k).
- Update trailing submatrix of size roughly (n−k−1)².
- Total operation count is O(n³).

**Solving one RHS:**

- Permute b: O(n).
- Forward substitution through L: O(n²).
- Back substitution through U: O(n²).

Total per RHS:

\[
\boxed{O(n^2)}.
\]

**Solving k RHS:**

\[
\boxed{O(n^3+k n^2)}.
\]

**Space:**

- Storing dense lu matrix: O(n²).
- Storing pivot: O(n).
- Storing one b,y,x: O(n).
- If holding all of B and X of size n×k: extra O(nk).

In the example code:

\[
\boxed{\text{Batch output storage }O(n^2+nk).}
\]

If RHS vectors arrive sequentially and do not all need to be kept in memory, one can read each b, solve, and emit output, using only O(n²+n) memory beyond the active input.

### Practical Runtime of Optimized Libraries

Although `solveColumns` calling `solve` k times is clean and instructive, large numerical libraries typically solve the entire RHS matrix via blocked operations, leveraging **BLAS** and CPU/GPU architecture. Asymptotic order remains O(kn²), yet memory traffic and execution speed can differ dramatically.

## 13. What Does Pivoting Help With, and What Does It Not?

An invertible matrix can have a zero pivot if rows are not swapped. Partial pivoting picks the largest-magnitude pivot in the remaining column, avoiding division by 0 whenever possible and typically curbing excessively large multipliers.

With the largest pivot in the column, multipliers below the pivot at that step satisfy:

\[
|m_{ik}|\le1
\]

in exact arithmetic. This is an important aid for Gaussian elimination stability.

However:

- Partial pivoting **does not turn every matrix into a well-conditioned problem**.
- There is no guarantee of many accurate digits if A is **near-singular**.
- Special matrices can experience large **pivot growth** even with partial pivoting.
- Double arithmetic still incurs rounding errors.
- Picking the max in one column differs from **complete pivoting** (picking max over the entire remaining submatrix and swapping columns too).

### Do Not Mix Up Singular and Ill-Conditioned

**Singular:** A has no inverse; there may be no solution or infinitely many solutions depending on b.

**Near-singular / ill-conditioned:** A may still be invertible, yet the solution is **very sensitive** to tiny perturbations in A or b.

Example:

\[
A_\varepsilon=
\begin{bmatrix}
1&1\\
1&1+\varepsilon
\end{bmatrix}
\]

has determinant \(\varepsilon\). When \(\varepsilon\ne0\), A is mathematically invertible; yet for tiny \(\varepsilon\), the system can be severely ill-conditioned and a practical pivot threshold may reject it.

Do not report “matrix is definitely singular” merely because a pivot falls below a relative threshold. State accurately: **“singular or near-singular under the chosen tolerance.”**

## 14. Pivot Thresholds and Scaling Options

The code uses:

\[
\boxed{\tau=\text{relTolerance}\cdot\|A\|_\infty}
\]

with:

\[
\|A\|_\infty
=\max_i\sum_j|A_{ij}|.
\]

If the best pivot at some step does not exceed τ, the code rejects.

With `relTolerance=1e-12`, this is an **easy-to-follow illustrative rule**. No single tolerance is optimal for all problems.

### Why Does the Scale of A Matter?

Consider matrices whose rows/columns span vastly different scales. A pivot small relative to \(\|A\|_\infty\) does not necessarily mean **the whole system** is unsolvable; conversely, a seemingly large pivot does not guarantee good conditioning.

Thus specialized libraries may use:

- **Scaled partial pivoting**: compares pivot magnitude against row scale.
- **Equilibration**: balances row/column scales prior to solving.
- **Rank** or **condition estimation** checks.
- **QR/SVD** when near-singular or rank-deficient systems require more reliable handling.

This lesson uses column-max pivoting to explain standard LU, without claiming threshold τ is an exact rank classifier for every matrix.

### When Is tolerance=0 Used?

A threshold of 0 rejects only exact 0 or non-finite pivots. It **does not guarantee numerical stability**: a tiny nonzero pivot can yield very noisy results. Conversely, too large a positive tolerance can reject matrices that are invertible and solvable.

In production systems, choose the policy according to data scale, required accuracy, and problem specifics.

## 15. Residual and Solution Error Are Two Different Things

After obtaining approximate solution \(\hat x\), we check the **residual**:

\[
\boxed{r=A\hat x-b}.
\]

Infinity norm:

\[
\boxed{\|r\|_\infty=\max_i|r_i|}.
\]

If the residual is small, \(\hat x\) nearly satisfies the input equations. However, **this does not imply \(\hat x\) is close to the true solution in every norm**, especially when A is ill-conditioned.

### Relative Backward Error

A better metric when data scale varies is:

\[
\boxed{
\eta=
\frac{\|A\hat x-b\|_\infty}
{\|A\|_\infty\|\hat x\|_\infty+\|b\|_\infty}.
}
\]

When the denominator is 0, define a special rule, e.g., if the numerator is also 0 set η=0 by convention.

Quantity η indicates **how small a relative perturbation** to the data suffices for \(\hat x\) to be the exact solution of a nearby system.

### Matrix Condition Number

Condition number in a compatible norm:

\[
\kappa(A)=\|A\|\cdot\|A^{-1}\|.
\]

When \(\kappa(A)\) is huge, a small backward error can still accompany a large **forward error** in the solution. That is why a near-zero residual **is not enough** to claim high solution accuracy.

### Checking Multiple Solutions

For \(AX=B\), one can check:

\[
R=AX-B
\]

and the max norm of R, or check each column \(A x^{(j)}-b^{(j)}\). In particular, always use the **original matrix A**, not the factored lu array; the two matrices hold different contents.

## 16. Why Should You Usually Not Compute A⁻¹ and Multiply by b?

In theory:

\[
x=A^{-1}b
\]

when A is invertible. Yet to **solve linear systems numerically**, explicitly forming the inverse matrix is usually **unnecessary**.

Drawbacks of inverting first:

- Still requires a numerical method to compute the inverse, usually no cheaper than factorization.
- Must store all of \(A^{-1}\) when it is not needed for anything else.
- Multiplying an approximate inverse by b can add rounding error and is not generally the most stable solve method.
- Encourages the misconception that singular systems can be solved via an “approximate inverse” without conditioning analysis.

**Rule of thumb:** when needing the solution to Ax=b, prefer calling a **factorization-based solver**, rather than forming \(A^{-1}\) just to multiply by b. If the inverse is genuinely needed for an analyzed application, it is a separate output requiring its own cost/accuracy evaluation.

## 17. Other Factorizations Worth Knowing

LU with partial pivoting suits many **dense, invertible** square matrices. However, not every system should use LU.

### A. Cholesky for Symmetric Positive Definite A

If A satisfies:

\[
A=A^T,\qquad x^T A x>0\ \forall x\ne0,
\]

then A is **symmetric positive definite (SPD)** and has a Cholesky factorization:

\[
\boxed{A=LL^T}.
\]

We solve:

\[
Ly=b,\qquad L^T x=y.
\]

Advantages: exploits symmetry, typically needing fewer operations and less memory than general LU, provided data is genuinely SPD.

Example:

\[
A=\begin{bmatrix}4&1\\1&3\end{bmatrix},\quad
b=\begin{bmatrix}1\\2\end{bmatrix}.
\]

Solution:

\[
x=\begin{bmatrix}1/11\\7/11\end{bmatrix}
\approx\begin{bmatrix}0.090909\\0.636364\end{bmatrix}.
\]

The Java code still solves this example with LU to reuse one API; if A is known to be SPD, **Cholesky** is usually preferable.

### B. QR for Least Squares and Rectangular Matrices

For rectangular \(m\times n\) A, a common problem is:

\[
\min_x\|Ax-b\|_2.
\]

QR factorization:

\[
\boxed{A=QR}
\]

with Q having orthonormal columns and R upper triangular, is commonly used for **least squares**. QR (especially Householder) is more stable than forming **normal equations** \(A^TAx=A^Tb\), which can square the condition number.

If multiple vectors b share A, **Q/R can be reused** similarly to LU, though the problem and solve formulas differ.

### C. SVD for Rank Deficiency and Severely Ill-Conditioned Problems

Singular value decomposition:

\[
\boxed{A=U\Sigma V^T}
\]

exposes singular values, rank, and sensitivity. SVD is valuable for **rank-deficient systems**, minimum-norm solutions, pseudoinverses, and problems requiring regularization.

SVD is generally costlier than LU/Cholesky/QR, yet yields deeper insight into rank structure and conditioning.

### D. Sparse Matrices: Sparse LU/Cholesky

If A is huge and mostly zeros, storing `double[n][n]` wastes O(n²) memory. **Sparse direct solvers** use sparse storage, fill-reducing orderings, and separate **symbolic factorization** from **numeric factorization**.

For multiple systems with the **same sparsity pattern** but changing numerical entries, part of the symbolic work can be reused; however, **numerical L/U entries generally cannot be reused** when values of A change.

## 18. When Can a Factorization Be Reused?

### Valid Cases

- **A is unchanged**, different RHS b need solving.
- One RHS is updated over many steps while **matrix A remains fixed**.
- Multiple columns in \(AX=B\) must be solved for the same A.
- Tasks needing LU properties like determinant or extra solves without refactoring.

### Cases Requiring Reconsideration

- **A changes by even one entry:** old LU is generally no longer the factorization of the new A.
- **Rows/columns of A are permuted differently:** corresponding transformations and RHS must be managed.
- **A^T x=b:** L/U factors can be leveraged with a dedicated transpose-solve algorithm, but you must **not** call ordinary `solve(b)` and treat it as solving A^T.
- **Low-rank updates to A:** Sherman–Morrison/Woodbury update techniques exist under suitable conditions, though they are not unconditionally stable and require invertibility checks.
- **Sparsity pattern of A changes:** even symbolic factorization may no longer apply.

**Principle:** a factorization belongs to the **coefficient matrix at factorization time**. Only solves using that exact matrix benefit directly from reuse.

## 19. Singular, Non-Unique, and Least-Squares Cases

For **singular** square A:

- No x satisfying Ax=b may exist.
- Or infinitely many solutions exist if b lies in the column space.
- Do not assume “unique solution” just because row count equals column count.

Pivoted LU **must never divide by a zero pivot**. The demo code rejects when a pivot fails the threshold, leaving the caller to choose appropriate handling.

To seek a **least squares** or minimum-norm solution, use QR/SVD and state the optimality criterion clearly. Never arbitrarily replace a 0 pivot with epsilon and claim to have solved the original system exactly.

### A Singular Example

\[
A=\begin{bmatrix}1&2\\2&4\end{bmatrix}.
\]

The second row is twice the first, so rank is 1; determinant is 0. With b=[3,6], infinitely many solutions exist; with b=[3,7], no exact solution exists.

The LU code rejects both when factoring A, because the API's goal is **unique solves for invertible square A**, not rank-deficient handling.

## 20. Common Mistakes

1. **Running Gaussian elimination from scratch for each b** despite fixed A, wasting O(kn³).
2. **Factoring without pivoting on matrices with zero pivots**, dividing by 0 even when A is invertible.
3. **Confusing PA=LU with A=LU**, ignoring P.
4. **Forgetting to permute b**, solving \(LUx=b\) instead of \(LUx=Pb\).
5. **Confusing pivot[i] as the new position of original row i**, instead of which original row sits at new row i in the API.
6. **Swapping only the U portion of two rows during a later pivot**, failing to swap stored L multipliers.
7. **Having non-unit diagonal in L while still skipping division in forward substitution**.
8. **Running forward substitution bottom-up**, violating L's dependency order.
9. **Running back substitution top-down**, violating U's dependency order.
10. **Dividing by the wrong \(U_{ii}\)** or mixing up L/U storage in the lu array.
11. **Treating each row of B as an RHS when the API expects columns**, returning transposed X.
12. **Mutating A after factoring while continuing to use old LU**, solving the wrong system.
13. **Modifying the factorization during solve** unnecessarily, corrupting subsequent solves.
14. **Performing floating-point ops without checking NaN/Infinity**, propagating errors into every solution.
15. **Treating a small pivot as exact zero**, rejecting an invertible matrix without explanation.
16. **Treating a nonzero pivot as a guarantee of accurate solution**, ignoring conditioning.
17. **Picking a fixed absolute tolerance** across all scales without analyzing data.
18. **Only printing the solution without checking \(Ax-b\)**, missing permutation bugs.
19. **Checking residual against lu instead of original A**, checking the wrong system.
20. **Believing small residual proves small forward error**, ignoring \(\kappa(A)\).
21. **Computing A⁻¹ just to multiply by b**, when an LU solver solves directly.
22. **Using dense LU on a huge sparse matrix** without memory analysis.
23. **Using Cholesky on non-SPD matrices**, risking square roots of non-positive numbers.
24. **Using normal equations on ill-conditioned least squares without understanding the risk**, squaring condition errors.
25. **Treating LU as the only solver for rank-deficient matrices**, rather than defining optimal/feasible solutions.
26. **Treating tiny determinant as a complete conditioning test**, whereas scale and condition number are subtler.
27. **Failing to test matrices needing row swaps**, so buggy pivot code passes on diagonally dominant cases but fails on zero pivots.
28. **Failing to test RHS with negative solutions**, hiding sign bugs in triangular solves.
29. **Failing to test multiple RHS together**, letting row/column transpositions go undetected.
30. **Failing to verify \(PA=LU\)**, leaving permutation bugs hidden when a few solutions coincidentally match.
31. **Using float/double for large integer entries without precision checks**, losing significant digits.
32. **Forgetting O(n³) is a dense-matrix bound**, not valid for all sparse/special matrices.
33. **Reusing LU for A^T without changing solve formulas**, solving the transpose system wrongly.
34. **Failing to distinguish unique solutions from infinite/no-solution cases**, mislabeling approximations as exact.
35. **Failing to store and apply the same pivot order to all RHS**, causing inconsistent results.

## 21. Independent Testing Strategy

**Verify exact identity PA=LU.** After factoring, reconstruct L/U and the permutation array, check:

\[
\|PA-LU\|_\infty
\]

is small relative to matrix scale. For small numeric tests, check elementwise within an appropriate error threshold.

**Test with planted solutions.** Generate a vector \(x^\star\) first, compute \(b=Ax^\star\), then call the solver. If A is well-conditioned, the result must be close to \(x^\star\).

**Test multiple columns.** Generate k solutions \(x^{(1)},...,x^{(k)}\), assemble B from \(A x^{(j)}\), and batch-solve. Verify every column of X matches the planted solutions.

**Independent cross-check via Gauss–Jordan.** On small invertible systems, form augmented matrix \([A|b]\), normalize pivot rows, and eliminate both above and below to get the solution. This uses a different operation flow from LU+triangular substitution, catching implementation bugs.

**Check residuals.** Compute \(A\hat x-b\) using input A. When data scales vary, consider relative residuals as well.

**Test edge and bad cases:**

- 1×1 matrix.
- Identity matrix.
- Diagonal matrix with varying coefficients.
- Matrices requiring row swaps at the first or later pivots.
- Matrices with duplicate or proportional rows.
- Near-singular yet mathematically invertible matrices.
- Matrices with negative/zero values and RHS with negative entries.
- B with k=1, k>1, or k=0 per API contract.
- Mismatched RHS dimensions or NaN/Infinity entries.
- Ragged matrices missing elements in a row.
- Large/small data scales, observing tolerance and residual.

**Error threshold note:** an absolute threshold of \(10^{-8}\) works for small, moderately scaled test suites like in Java. For very large or very small data, adjust relative to problem scale and precision rather than keeping a hardcoded epsilon mechanically.

## 22. Self-Study Questions

**Q1.** When does reusing LU provide clear benefits?

*Answer:* When **A stays fixed** and many different right-hand sides b must be solved.

**Q2.** Write the LU factorization with partial pivoting.

*Answer:* \(\boxed{PA=LU}\).

**Q3.** In that factorization, what types of matrices are L and U?

*Answer:* L is **lower triangular** with 1s on the diagonal; U is **upper triangular**.

**Q4.** To solve Ax=b from PA=LU, which two systems are solved?

*Answer:* \(Ly=Pb\), then \(Ux=y\).

**Q5.** Why must b be permuted?

*Answer:* Because row swaps produced PA; the equivalent system is \(PAx=Pb\).

**Q6.** What does each solve reusing LU cost?

*Answer:* **O(n²)** per RHS for a dense matrix.

**Q7.** For k RHS, what is the total time including factorization and solves?

*Answer:* **O(n³+kn²)**.

**Q8.** In the lesson's example A, which row is chosen as the first pivot?

*Answer:* **Row index 1**, because magnitude 4 at the top of the column is largest.

**Q9.** What is the example's permutation array?

*Answer:* **[1,0,2]**.

**Q10.** With b1=[5,-2,9], what is Pb1?

*Answer:* **[-2,5,9]**.

**Q11.** Solving Ly=Pb1 for the example yields what y?

*Answer:* **[-2,6,2]**.

**Q12.** What is the final solution of the first system?

*Answer:* **x=[1,1,2]**.

**Q13.** Why store multipliers m_ik?

*Answer:* They form the subdiagonal part of L, reused in forward substitution.

**Q14.** When swapping two rows at step k>0, can we swap only columns ≥k?

*Answer:* Not with the packed lu representation in this lesson; previously recorded L multipliers must also swap to preserve \(PA=LU\).

**Q15.** If A is symmetric positive definite, which factorization is often better suited than LU?

*Answer:* **Cholesky**, \(A=LL^T\).

**Q16.** If A is rectangular in a least-squares problem, what should be considered?

*Answer:* **QR**, or SVD when complex rank/conditioning handling is needed.

**Q17.** Does A=[[1,2],[2,4]] have a unique solution for every b?

*Answer:* No. A is singular, so some b have no solution and some have infinitely many.

**Q18.** Does a pivot below threshold prove A is strictly singular?

*Answer:* No. A could be **near-singular** or unfavorably scaled; it is a numerical threshold decision.

**Q19.** If the residual is small, is the solution guaranteed close to the true solution?

*Answer:* Not necessarily; one must examine the **condition number** of A.

**Q20.** Should we invert A and multiply by each b here?

*Answer:* Usually **no**; solving from LU is more stable and practically efficient.

**Q21.** In an n×k matrix B, where does each right-hand side sit?

*Answer:* **One column** of B, per this lesson's API.

**Q22.** After one entry of A changes, can old LU be reused automatically?

*Answer:* **No**; a new factorization or a suitably justified update method is needed.

**Q23.** Why should double results not be compared with `==` in numerical tests?

*Answer:* Rounding error can create tiny discrepancies; check using a properly scaled threshold.

**Q24.** Given a known solution x*, how do you build b to test a solver?

*Answer:* Compute **b=A·x***, solve, and compare the returned solution with x*.

**Q25.** To solve A^T x=b from LU of A, can the current `solve` be used unchanged?

*Answer:* **No**. A transpose-solve procedure corresponding to U^T, L^T, and the permutation is required.

**Summary:** When multiple linear systems share the same coefficient matrix **A**, **factor A once** and reuse the factors to solve each right-hand side quickly. With **LU and partial pivoting**, the factorization is \(PA=LU\), and each solution is computed via **\(Ly=Pb\)** then **\(Ux=y\)**. Dense-matrix cost is **O(n³)** to factor and **O(n²)** per RHS, or **O(n³+kn²)** for k systems. The Java 17 code demonstrates row permutations, packed L/U storage, solving multiple columns of B, verifying \(PA=LU\) and residuals, and cross-checking via Gauss–Jordan. When A is near-singular, a small residual does not guarantee an accurate solution; check **conditioning**, pick appropriate thresholds/scaling, or use **Cholesky, QR, SVD** according to system structure.

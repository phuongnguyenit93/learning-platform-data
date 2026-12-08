# Solving Linear Systems with Gaussian Elimination and Pivoting

## 1. Problem: Solving a System of Linear Equations

A **system of linear equations** with m equations and n unknowns x₁,x₂,…,xₙ is written:

~~~text
a11*x1 + a12*x2 + ... + a1n*xn = b1
a21*x1 + a22*x2 + ... + a2n*xn = b2
...
am1*x1 + am2*x2 + ... + amn*xn = bm
~~~

In matrix form this is **A·x=b**, where A has dimensions m×n, x has n components, and b has m components. The goal is not merely to find a sequence of numbers: we must also know whether the system **has a unique solution, infinitely many solutions, or no solution**.

Example of three equations in three unknowns:

~~~text
 2x +  y - z =  8
-3x -  y +2z = -11
-2x +  y +2z = -3
~~~

The solution is **(x,y,z)=(2,3,−1)**. Substituting into each equation:

~~~text
2*2+3-(-1) = 8
-3*2-3+2*(-1) = -11
-2*2+3+2*(-1) = -3
~~~

**Gaussian elimination** transforms the system into triangular form or **row echelon form** and then uses **back substitution** to find the solution. **Pivoting** avoids division by 0 and reduces floating-point error in many situations.

### Assumptions in This Lesson

- Coefficients and right-hand side are real numbers represented as `double` in the Java 17 program.
- An input may be square (m=n), underdetermined (m<n), or overdetermined (m>n).
- Variables in the array are ordered x[0] through x[n−1]. Row i holds the coefficients of equation i.
- We use **partial pivoting**: only **row swaps**, no column swaps/variable reordering.
- The code uses a threshold `epsilon` to treat small values as 0; therefore solution classification in `double` is **numerical approximation**, distinct from exact rank proofs over rational numbers.

## 2. The Augmented Matrix [A|b]

Instead of carrying x,y,z symbols through every step, combine coefficients and right-hand side into an **augmented matrix**:

~~~text
[  2   1  -1 |   8 ]
[ -3  -1   2 | -11 ]
[ -2   1   2 |  -3 ]
~~~

Each row represents an equation. The vertical bar separates variable coefficients from the right-hand side; in Java code, this is simply the last column `aug[row][n]`, with no separate element for the bar.

### Three Elementary Operations Preserving the Solution Set

1. **Swap two rows:** reorder the equations.
2. **Multiply a row by a nonzero number:** scales equation coefficients without changing solutions.
3. **Add a multiple of one row to another row:** replace equation i with equation i plus λ times equation j.

These are invertible row operations in exact arithmetic. The solution set of the system is unchanged, even though intermediate coefficients look completely different.

**Never** apply row operations only to coefficient columns while forgetting column b: doing so changes matrix A while leaving the right-hand side intact, creating a different system.

### Goal of Gaussian Elimination

After transformations, we want pivots from left to right and zeros **below each pivot**:

~~~text
[ p11  *    *    | * ]
[  0   p22  *    | * ]
[  0    0   p33  | * ]
~~~

Rank-deficient systems may have **pivotless columns**, all-zero rows, or contradictory rows `0 0 ... 0 | c` with c≠0. Not every system reduces to a triangular matrix with pivots down the entire diagonal.

## 3. Choosing a Pivot and Eliminating a Column

Suppose we are at row `pivotRow` and coefficient column `col`. A valid pivot must be **nonzero** in exact arithmetic; otherwise, we cannot divide when computing the elimination factor.

**Partial pivoting** chooses row `best` among rows `pivotRow` through m−1 having the largest absolute value in column `col`:

~~~text
best = argmax_{r=pivotRow..m-1} |aug[r][col]|
~~~

If `|aug[best][col]|` is larger than the chosen threshold:

1. Swap row `pivotRow` with `best`.
2. For each row r below, compute:

~~~text
factor = aug[r][col] / aug[pivotRow][col]
row[r] = row[r] - factor * row[pivotRow]
~~~

3. Set `aug[r][col]=0` (that entry has been eliminated).
4. Advance to the next column and next pivot row.

If all candidates in the column are near 0 per `epsilon`, **skip that column**; a pivotless column can correspond to a **free variable** if the system is consistent.

### Why Pick the Largest Absolute Value?

If the pivot is tiny, `factor` can become huge, amplifying rounding error. Picking the largest magnitude in the column avoids using a tiny pivot when a better candidate lies directly below.

Example:

~~~text
0*x + 2*y = 4
1*x + 1*y = 3

[0 2 | 4]
[1 1 | 3]
~~~

The entry at (row 0, col 0) is 0, yet this column has 1 in the row below. Swap rows:

~~~text
[1 1 | 3]
[0 2 | 4]
~~~

From row 2 we get y=2, back-substituting into row 1: x=1. **Neither conclude no solution nor divide by a 0 pivot**.

### Pivoting Is Not Just About Avoiding Zero

Even when the leading pivot is nonzero, a larger pivot in a lower row can still help. In practical systems, use at least **partial pivoting** rather than forcing original equation order.

Row swaps **do not change variable order**. If using **complete pivoting** (swapping columns as well), variable permutations must be tracked to restore the solution to its original order.

## 4. Tracing a 3×3 System with a Unique Solution

Consider the system:

~~~text
 2x +  y - z =  8
-3x -  y +2z = -11
-2x +  y +2z = -3
~~~

Initial augmented matrix:

~~~text
[  2   1  -1 |   8 ]
[ -3  -1   2 | -11 ]
[ -2   1   2 |  -3 ]
~~~

In column x, the largest magnitude is 3 in the second row. Swap row 1 and row 2:

~~~text
[ -3  -1   2 | -11 ]
[  2   1  -1 |   8 ]
[ -2   1   2 |  -3 ]
~~~

Use the pivot row to eliminate x from the two rows below, obtaining (written as fractions to avoid rounding):

~~~text
[ -3   -1     2   | -11   ]
[  0   1/3   1/3  |  2/3 ]
[  0   5/3   2/3  | 13/3 ]
~~~

At column y, pick the row with larger magnitude among the last two rows: **5/3** is larger than **1/3**, so swap the last two rows:

~~~text
[ -3   -1     2   | -11   ]
[  0   5/3   2/3  | 13/3 ]
[  0   1/3   1/3  |  2/3 ]
~~~

Eliminate y in the last row using factor (1/3)/(5/3)=1/5:

~~~text
[ -3   -1     2   | -11   ]
[  0   5/3   2/3  | 13/3 ]
[  0    0    1/5  | -1/5 ]
~~~

Back substitution:

~~~text
(1/5)*z = -1/5                  => z = -1
(5/3)*y + (2/3)*z = 13/3        => y = 3
-3*x - y + 2*z = -11            => x = 2
~~~

Thus (2,3,−1) satisfies both back substitution and the original system. In Java code, intermediate floats may display differently from exact fractions, but rounding is done **only when printing**, never during the elimination loop.

## 5. Echelon Form, Pivot Columns, and Free Variables

A system does not necessarily have n pivots. Example of two equations in three unknowns:

~~~text
x + 2y - z = 3
2x +4y -2z = 6
~~~

The second equation is simply twice the first; they impose only **one independent condition**. After elimination:

~~~text
[2 4 -2 | 6]
[0 0  0 | 0]
~~~

Only column x (column 0) has a pivot. Columns y and z lack pivots and are **two free variables**. Let y=s, z=t:

~~~text
x + 2s - t = 3

x = 3 - 2s + t
y = s
z = t
~~~

There are infinitely many solutions as s,t range over real numbers. Setting both free variables to 0 gives a **particular solution**:

~~~text
(x,y,z) = (3,0,0)
~~~

This is a **valid solution, not a unique solution**. A program returning `(3,0,0)` without an `INFINITE` status would be misleading.

### Pivotless Columns Must Be Recorded

For an m×n system, a correct algorithm for rectangular matrices must store `pivotColumns`. If no pivot is found in a column, we **do not increment the pivot row** for that column, yet still proceed to the next column.

Example:

~~~text
0*x + 2*y + z = 5
0*x + 0*y + z = 1
~~~

Column x has no pivot; pivots lie in y and z. If code assumes pivots sit consecutively at columns 0,1,..., back substitution will break.

## 6. Distinguishing No Solution, Unique, and Infinitely Many Solutions by Rank

**Rank** of a matrix is the number of linearly independent rows (or columns). In exact elimination, the rank of A is the number of pivots found in the coefficient columns.

Notation:

~~~text
rankA   = rank(A)
rankAug = rank([A|b])
n       = number of unknowns
~~~

**Rouché–Capelli theorem** for linear systems:

| Condition | Conclusion |
| --- | --- |
| rankA < rankAug | **No solution** |
| rankA = rankAug = n | **Unique solution** |
| rankA = rankAug < n | **Infinitely many solutions** (over real numbers) |

If there is a row:

~~~text
[0 0 ... 0 | c], c != 0
~~~

that row represents `0=c`, a contradiction. Because the augmented matrix adds exactly **one column**, rankAug can only be rankA or rankA+1. Hence we can record `rankAug = rankA+1` as soon as a contradictory row is detected.

### No-Solution Example

~~~text
x + 2y - z = 3
2x +4y -2z = 7
~~~

The two left-hand sides are dependent, yet the right-hand sides are not in the same ratio. Elimination yields:

~~~text
[2 4 -2 |  7]
[0 0  0 | -1/2]
~~~

Since the last row demands 0=−1/2, the system has no solution; `rank(A)=1`, `rank([A|b])=2`.

### Unique Despite Extra Equations

~~~text
x + y = 3
2x + 2y = 6
x - y = 1
~~~

There are m=3 equations, n=2 unknowns. The second row is redundant, yet two independent conditions uniquely determine `(2,1)`. `rankA=rankAug=2=n`, so **unique solution**.

### All-Zero Coefficients Example

~~~text
0*x+0*y=0
0*x+0*y=0
~~~

RankA=rankAug=0<n=2, so every pair (x,y) is a solution: infinitely many solutions. If one RHS changes to 1 then rankAug=1>rankA, no solution.

## 7. Pseudocode for Gaussian Elimination with Partial Pivoting

Below is the general procedure for m equations and n unknowns:

~~~text
solve(A,b,epsilon):
    aug = copy of [A|b]
    pivotRow = 0
    pivotCols = []

    for col = 0..n-1:
        if pivotRow == m:
            break

        best = row argmax abs(aug[r][col])
               for r in [pivotRow, m-1]

        if abs(aug[best][col]) <= epsilon:
            continue      // column has no pivot

        swap aug[pivotRow] and aug[best]
        pivotCols.push(col)

        for r = pivotRow+1..m-1:
            factor = aug[r][col] / aug[pivotRow][col]
            aug[r][col] = 0

            for j = col+1..n:   // include RHS column n
                aug[r][j] -= factor*aug[pivotRow][j]

        pivotRow++

    rankA = length(pivotCols)

    if exists row with all abs(coeff)<=epsilon
                      AND abs(rhs)>epsilon:
        return NO_SOLUTION

    solution[0..n-1] = 0  // free variables = 0

    for pivot index i from rankA-1 down to 0:
        col = pivotCols[i]
        value = aug[i][n]
        for j = col+1..n-1:
            value -= aug[i][j] * solution[j]

        solution[col] = value / aug[i][col]

    if rankA == n:
        return UNIQUE, solution
    else:
        return INFINITE, solution, pivotCols
~~~

In exact-arithmetic theory, the “zero” check means literally **equal to 0**. In the Java `double` implementation, `epsilon` is a threshold decision; the code returns an **estimated** rank and one must check whether the threshold suits the data scale.

### Invariant of the Elimination Loop

After selecting k pivots:

- Processed pivot columns have 0 in rows **below the pivot row**.
- Pivot columns strictly increase from left to right.
- Each row swap and row-multiple subtraction preserves the solution set **in exact arithmetic**.
- The uneliminated submatrix lies below and right of the pivots; completed pivot columns need not be revisited.

An easily missed detail is that column b at `aug[r][n]` **must** be updated in the inner loop, as it holds the transformed right-hand side.

## 8. Back Substitution and Recovering the Solution

After elimination, the i-th pivot row has the form:

~~~text
aug[i][pivotCols[i]] * x[pivotCols[i]]
 + sum over j>pivotCols[i] of aug[i][j]*x[j]
 = aug[i][n]
~~~

Since entries below pivots are zero, solve from the **last pivot row back to the first**:

~~~text
x[pivotCols[i]] =
   (aug[i][n] -
    SUM_{j>pivotCols[i]} aug[i][j]*x[j])
   / aug[i][pivotCols[i]]
~~~

If the system is rank-deficient, we may set free variables to 0 to obtain **a particular solution**. However, the number of free variables `n−rankA` must be reported clearly; if greater than 0 and consistent, infinitely many solutions exist.

### General Solution and Null Space Basis

In linear algebra, for a consistent system A·x=b, the solution set has the form:

~~~text
x = particular + z
A*z = 0
~~~

The space of z satisfying A·z=0 is called the **null space (kernel)** of A, of dimension `n−rankA`.

To return **all solutions** or a full parameterization, one builds a null space basis, e.g., setting each free variable to 1 in turn and others to 0, then back-substituting in the homogeneous system. This lesson's Java code **returns only one particular solution** and the list of pivot columns; it does not claim to return a full null space basis.

### Gauss–Jordan vs. Standard Gaussian Elimination

- **Gaussian elimination:** eliminates entries **below** pivots, then performs back substitution.
- **Gauss–Jordan elimination:** eliminates both **above and below** pivots, usually normalizing pivots to 1, reaching reduced row echelon form (RREF).

Both use valid row operations and can incorporate pivoting, yet operation counts and solution extraction differ. The Java code uses Gaussian forward elimination + back substitution, not eliminating entries above pivots.

## 9. Java 17: Standalone Program Supporting Rectangular Matrices

The program `GaussianPivotDemo.java` uses:

- `solve(double[][] A,double[] b,int variables,double epsilon)`; the variable count is passed explicitly to handle **0 equations** or **0 unknowns**.
- `Status` distinguishing `UNIQUE`, `INFINITE`, `NO_SOLUTION`.
- `Result` storing rankA, rankAugmented, pivotColumns, particular solution (if any), and row swap count.
- Choosing the row with largest absolute value per column among unused rows.
- No column swaps, so the solution is returned in x[0]..x[n−1] order.
- Checking rectangular input, `NaN/Infinity`, positive epsilon, dimensions, and non-finite elimination results.
- Using `String.format(Locale.ROOT,"%.4f",...)` solely for stable printing; the algorithm never rounds mid-elimination.
- Independent verification of **625 integer 2×2 matrices** with entries in {−2,−1,0,1,2}, checking determinants and planted solutions against the right-hand side.

**Save the entire code below into `GaussianPivotDemo.java`:**

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.StringJoiner;

public class GaussianPivotDemo {

    public enum Status {
        UNIQUE,
        INFINITE,
        NO_SOLUTION
    }

    public record Result(
            Status status,
            int rankA,
            int rankAugmented,
            int[] pivotColumns,
            double[] particular,
            int rowSwaps) {}

    private static void validate(
            double[][] a, double[] b,
            int n, double epsilon) {

        if (a == null || b == null) {
            throw new IllegalArgumentException("null matrix or rhs");
        }
        if (n < 0 || n == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("invalid variable count");
        }
        if (!Double.isFinite(epsilon) || epsilon <= 0.0) {
            throw new IllegalArgumentException("invalid epsilon");
        }
        if (a.length != b.length) {
            throw new IllegalArgumentException("row count mismatch");
        }

        for (int i = 0; i < a.length; i++) {
            if (a[i] == null || a[i].length != n) {
                throw new IllegalArgumentException("ragged matrix");
            }
            if (!Double.isFinite(b[i])) {
                throw new IllegalArgumentException("non-finite rhs");
            }
            for (double v : a[i]) {
                if (!Double.isFinite(v)) {
                    throw new IllegalArgumentException(
                            "non-finite coefficient");
                }
            }
        }
    }

    public static Result solve(
            double[][] a, double[] b,
            int n, double epsilon) {

        validate(a, b, n, epsilon);
        int m = a.length;

        // Work on a copy, preserve caller's A and b.
        double[][] aug = new double[m][n + 1];
        for (int i = 0; i < m; i++) {
            System.arraycopy(a[i], 0, aug[i], 0, n);
            aug[i][n] = b[i];
        }

        int[] pivots = new int[Math.min(m, n)];
        int rank = 0;
        int swaps = 0;

        for (int col = 0; col < n && rank < m; col++) {
            // Partial pivoting: largest |entry| among unused rows.
            int best = rank;
            for (int r = rank + 1; r < m; r++) {
                if (Math.abs(aug[r][col])
                        > Math.abs(aug[best][col])) {
                    best = r;
                }
            }

            if (Math.abs(aug[best][col]) <= epsilon) {
                continue; // no pivot in this column
            }

            if (best != rank) {
                double[] tmp = aug[rank];
                aug[rank] = aug[best];
                aug[best] = tmp;
                swaps++;
            }

            pivots[rank] = col;
            double pivot = aug[rank][col];

            for (int r = rank + 1; r < m; r++) {
                double factor = aug[r][col] / pivot;
                aug[r][col] = 0.0;

                // Include the last column (RHS) in elimination.
                for (int j = col + 1; j <= n; j++) {
                    aug[r][j] -= factor * aug[rank][j];
                    if (!Double.isFinite(aug[r][j])) {
                        throw new ArithmeticException(
                                "non-finite elimination value");
                    }
                }
            }
            rank++;
        }

        int[] pivotCols = Arrays.copyOf(pivots, rank);

        // A zero coefficient row with nonzero RHS is 0 = c.
        boolean inconsistent = false;
        for (int r = 0; r < m; r++) {
            boolean allZero = true;
            for (int col = 0; col < n; col++) {
                if (Math.abs(aug[r][col]) > epsilon) {
                    allZero = false;
                    break;
                }
            }
            if (allZero && Math.abs(aug[r][n]) > epsilon) {
                inconsistent = true;
                break;
            }
        }

        if (inconsistent) {
            return new Result(
                    Status.NO_SOLUTION, rank, rank + 1,
                    pivotCols, null, swaps);
        }

        // Set all free variables to 0, then back substitute.
        double[] x = new double[n];
        for (int i = rank - 1; i >= 0; i--) {
            int col = pivotCols[i];
            double value = aug[i][n];

            for (int j = col + 1; j < n; j++) {
                value -= aug[i][j] * x[j];
            }

            x[col] = value / aug[i][col];
            if (!Double.isFinite(x[col])) {
                throw new ArithmeticException(
                        "non-finite solution value");
            }
            if (Math.abs(x[col]) <= epsilon) {
                x[col] = 0.0;
            }
        }

        return new Result(
                rank == n ? Status.UNIQUE : Status.INFINITE,
                rank, rank, pivotCols, x, swaps);
    }

    private static String showVector(double[] x) {
        if (x == null) {
            return "none";
        }
        StringJoiner joiner = new StringJoiner(", ", "[", "]");
        for (double value : x) {
            if (Math.abs(value) < 1e-10) {
                value = 0.0;
            }
            joiner.add(String.format(Locale.ROOT, "%.4f", value));
        }
        return joiner.toString();
    }

    private static void show(String name, Result result) {
        System.out.println(
                name + ": " + result.status()
                + ", ranks=" + result.rankA()
                + "/" + result.rankAugmented()
                + ", pivots="
                + Arrays.toString(result.pivotColumns())
                + ", x=" + showVector(result.particular()));
    }

    private static double residualInfinity(
            double[][] a, double[] b, double[] x) {
        double worst = 0.0;
        for (int i = 0; i < a.length; i++) {
            double sum = 0.0;
            for (int j = 0; j < x.length; j++) {
                sum += a[i][j] * x[j];
            }
            worst = Math.max(worst, Math.abs(sum - b[i]));
        }
        return worst;
    }

    private static int verifyAllSmallMatrices() {
        int checked = 0;
        int nonsingular = 0;
        int singular = 0;
        double eps = 1e-10;

        for (int aa = -2; aa <= 2; aa++) {
            for (int ab = -2; ab <= 2; ab++) {
                for (int ba = -2; ba <= 2; ba++) {
                    for (int bb = -2; bb <= 2; bb++) {
                        double[][] a = {
                                {aa, ab}, {ba, bb}
                        };
                        // Construct b from the known x=(2,-1).
                        double[] b = {
                                2.0 * aa - ab,
                                2.0 * ba - bb
                        };

                        Result result = solve(a, b, 2, eps);
                        int det = aa * bb - ab * ba;

                        if (det != 0) {
                            nonsingular++;
                            if (result.status() != Status.UNIQUE
                                    || Math.abs(
                                        result.particular()[0] - 2) > 1e-7
                                    || Math.abs(
                                        result.particular()[1] + 1) > 1e-7) {
                                throw new AssertionError(
                                        "Unexpected unique result");
                            }
                        } else {
                            singular++;
                            if (result.status() != Status.INFINITE) {
                                throw new AssertionError(
                                        "Unexpected singular result");
                            }
                        }

                        if (residualInfinity(a, b,
                                result.particular()) > 1e-8) {
                            throw new AssertionError("Residual mismatch");
                        }
                        checked++;
                    }
                }
            }
        }

        if (nonsingular != 496 || singular != 129) {
            throw new AssertionError("Determinant counts differ");
        }
        return checked;
    }

    public static void main(String[] args) {
        double eps = 1e-10;

        double[][] uniqueA = {
                { 2,  1, -1},
                {-3, -1,  2},
                {-2,  1,  2}
        };
        double[] uniqueB = {8, -11, -3};
        Result unique = solve(uniqueA, uniqueB, 3, eps);
        show("unique", unique);
        System.out.println("unique residual <= 1e-8: "
                + (residualInfinity(
                        uniqueA, uniqueB, unique.particular()) <= 1e-8));

        Result swap = solve(
                new double[][] {{0, 2}, {1, 1}},
                new double[] {4, 3}, 2, eps);
        show("zero initial pivot", swap);
        System.out.println("zero-pivot row swaps = "
                + swap.rowSwaps());

        double[][] dependent = {
                {1, 2, -1},
                {2, 4, -2}
        };
        show("infinite", solve(
                dependent, new double[] {3, 6}, 3, eps));
        show("inconsistent", solve(
                dependent, new double[] {3, 7}, 3, eps));

        show("overdetermined", solve(
                new double[][] {
                    {1, 1},
                    {2, 2},
                    {1, -1}
                },
                new double[] {3, 6, 1}, 2, eps));

        show("all-zero equations", solve(
                new double[][] {
                    {0, 0},
                    {0, 0}
                },
                new double[] {0, 0}, 2, eps));

        show("zero variables", solve(
                new double[][] {{}, {}},
                new double[] {0, 0}, 0, eps));
        show("zero-variable contradiction", solve(
                new double[][] {{}, {}},
                new double[] {0, 1}, 0, eps));

        show("no equations", solve(
                new double[0][0], new double[0], 2, eps));

        System.out.println(
                "small 2x2 systems checked = "
                + verifyAllSmallMatrices());
    }
}
~~~

**Compile and run:**

~~~bash
javac GaussianPivotDemo.java
java GaussianPivotDemo
~~~

**Exact stdout:**

~~~text
unique: UNIQUE, ranks=3/3, pivots=[0, 1, 2], x=[2.0000, 3.0000, -1.0000]
unique residual <= 1e-8: true
zero initial pivot: UNIQUE, ranks=2/2, pivots=[0, 1], x=[1.0000, 2.0000]
zero-pivot row swaps = 1
infinite: INFINITE, ranks=1/1, pivots=[0], x=[3.0000, 0.0000, 0.0000]
inconsistent: NO_SOLUTION, ranks=1/2, pivots=[0], x=none
overdetermined: UNIQUE, ranks=2/2, pivots=[0, 1], x=[2.0000, 1.0000]
all-zero equations: INFINITE, ranks=0/0, pivots=[], x=[0.0000, 0.0000]
zero variables: UNIQUE, ranks=0/0, pivots=[], x=[]
zero-variable contradiction: NO_SOLUTION, ranks=0/1, pivots=[], x=none
no equations: INFINITE, ranks=0/0, pivots=[], x=[0.0000, 0.0000]
small 2x2 systems checked = 625
~~~

### Output Explanation

- `unique` finds the exact solution (2,3,−1) with tiny residual.
- `zero initial pivot` forces a **row swap** because the entry at row 0, col 0 is 0; result is (1,2) with 1 row swap.
- `infinite` has rank 1 less than 3; returns particular solution (3,0,0), with two free variables.
- `inconsistent` has rank(A)=1, rank([A|b])=2 and no solution.
- `overdetermined` has 3 equations, 2 unknowns, yet rank=2 so unique solution (2,1).
- All-zero system with two unknowns has infinitely many solutions; when unknowns=0 and all RHS=0, the empty tuple `[]` is **unique** in R⁰.
- If unknowns=0 and an equation `0=1` exists, no solution.
- If no equations exist with two unknowns, every pair is a solution; code returns particular solution (0,0).

### What Was Automatically Verified?

`verifyAllSmallMatrices` iterates through all 2×2 matrices with four entries in {−2,−1,0,1,2}: there are 5⁴=625 matrices.

For each A, the code constructs b=A·(2,−1), so the **system is consistent**. A completely independent oracle from the 2×2 determinant:

~~~text
det(A) = a00*a11 - a01*a10

det != 0 -> unique
det == 0 -> infinite (because b was constructed as A*x)
~~~

Among the 625 matrices there are **496 nonsingular** and **129 singular** matrices. When unique, the solution must be close to (2,−1); when infinite, the algorithm's particular solution must satisfy A·x≈b. The code verifies residual error at most 1e−8 before printing the count.

Testing is a good cross-check for a **specific implementation**, though it does not replace proving that row operations preserve solutions or the limits of double arithmetic.

## 10. Proof of Correctness of Gaussian Elimination

The argument here addresses **exact arithmetic** first, before discussing practical double errors.

**Proposition 1 – Each step preserves the solution set.** Swapping rows merely reorders equations. Adding a multiple of one equation to another has an inverse operation (subtracting the same multiple). Hence if x solves the initial system, x solves the transformed system and vice versa.

**Proposition 2 – After k pivots, entries below each pivot are zero.** In pivot column col, row r below the pivot is updated:

~~~text
newAug[r][col] =
  aug[r][col] -
  (aug[r][col]/aug[pivotRow][col]) *
  aug[pivotRow][col]
= 0
~~~

Earlier pivot columns already equal 0 in rows below the pivot, and updates using the pivot row in the right submatrix do not destroy the eliminated structure.

**Proposition 3 – Rank-based classification.** If a row `0 0 ... 0 | c` (c≠0) exists, the equivalent system contains the impossible equation `0=c`, so no solution exists. If no contradictory row exists, pivot rows form independent equations. When every variable has a pivot column, the solution is uniquely determined. When pivot columns are missing, corresponding variables are free; over ℝ, there are infinitely many choices for free variables and corresponding solutions are recovered by back substitution.

**Proposition 4 – Back substitution is correct.** In the last pivot row, variables to the right are already known (or set to 0 if free), solving the last pivot variable correctly. Proceeding upward by induction, every pivot row is satisfied. Non-pivot rows are `0=0` if the system is consistent; thus the obtained solution satisfies the entire reduced system, as well as the original system by Proposition 1.

Therefore Gaussian elimination with nonzero pivot selection and exact arithmetic solves linear systems correctly or classifies all three solution statuses accurately.

## 11. Complexity Analysis

Let m be the number of equations, n the number of unknowns, and r the number of selected pivots, with `r<=min(m,n)`.

- Copying m×n coefficients and b: **O(mn+m)** time/space.
- For each column, finding pivot row by scanning remaining rows: at most **O(mn)** comparisons.
- Each pivot eliminates at most m−1 lower rows, updating at most n+1 entries per row: **O(mnr)** upper bound.
- Back-substituting r rows, reading at most n coefficients per row: **O(nr)**.
- Checking contradictory rows: **O(mn)**.
- Space for copying augmented matrix: **O(m(n+1))**; plus solution O(n), pivotColumns O(r).

For m,n≥1, the upper bound time is commonly written:

~~~text
O(m*n*min(m,n))
~~~

When m=n=N, this becomes **O(N³)** time and **O(N²)** space. If m=0 or n=0, examine initialization and classification operations directly; do not express bounds as an expression multiplied by 0 and read it as zero total work.

If multiple systems with the **same A but different RHS b** need solving, do not eliminate A from scratch for each b if the problem is large. One can factor once using **LU decomposition with pivoting**, then solve triangular systems for each RHS; that goes beyond the single-system elimination code of this lesson.

### Arithmetic Operation Complexity

The O(N³) model assumes coefficient addition/subtraction/multiplication/division takes O(1). If using exact rational fractions or BigInteger to avoid rounding error, numerator/denominator sizes can grow and operation cost is no longer constant.

## 12. Pivoting: None, Partial, Scaled, and Complete

### No Pivoting

Uses the current diagonal entry without swapping rows. If it is 0, the program may divide by 0 even though the system actually has a unique solution. If it is very small, rounding error can blow up.

### Partial Pivoting

Swaps rows to select the **largest absolute value in a column**, considering only unused rows. This is the standard choice in `double` solvers because it is relatively simple and improves numerical stability in many problems.

### Scaled Partial Pivoting

A variant considering the **ratio** between |a[r][col]| and a row scale (e.g., max absolute coefficient in the row) to avoid preferring a row merely because the entire row was multiplied by a huge factor.

When using scaled pivoting, clearly define the row norm, handle all-zero rows, and track scales across operations. Do not rename a plain max-|entry| selection “scaled” without actually dividing by the scale.

### Complete Pivoting

Selects the largest magnitude entry in the **entire uneliminated submatrix**, swapping both rows and columns. Because swapping columns corresponds to **reordering variables**, column permutations must be stored and inverted when returning the solution.

**The Java code in this lesson uses partial pivoting only.** It does not track column permutations and should not be adapted directly to complete pivoting without that tracking.

### Pivoting Does Not Cure Every Near-Singular System

An **ill-conditioned** matrix can still produce a solution highly sensitive to error even with partial pivoting. Distinguish algorithm stability from inherent problem sensitivity.

## 13. Epsilon, Scaling, and Near-Singular Systems

In **exact arithmetic**, an entry is a valid pivot iff nonzero. In `double`, a near-zero number may be rounding noise or a genuinely tiny pivot.

The Java code uses an absolute threshold:

~~~text
abs(value) <= epsilon
=> treat as 0
~~~

This is easy to understand and helpful for small-number examples, yet **scale-dependent**. Multiplying one equation by 10^−12 can change whether a pivot is treated as 0 if epsilon=10^−10 is kept fixed.

### Misclassification Example Due to Large Epsilon

Consider:

~~~text
x + y = 2
x + (1+10^(-12))*y = 2+10^(-12)
~~~

The mathematical determinant is 10^−12, so the system has the **unique solution (1,1)**. Yet when eliminating in double with `epsilon=10^−10`, the second pivot has magnitude around 10^−12, below threshold; the algorithm may **estimate rank=1** and call the system infinitely many solutions.

This is a limitation of **thresholding rules**, not proof that the algebraic system has infinitely many solutions. With input data already rounded into very close floating-point numbers, the situation can be even trickier.

### Relative Thresholds and Matrix Norms

For inputs with uneven scales, consider thresholds depending on matrix norm or column/row norms, e.g., `epsilonRelative * scale` combined with an absolute threshold under an explicit policy. Arbitrarily adding relative thresholds can also fail when rows differ wildly in magnitude.

In serious numerical applications, rank selection and singularity detection typically require **SVD/QR**, condition numbers, and problem-specific tolerances rather than a single fixed epsilon.

### Residual Error Differs from Solution Error

The **residual** of a solution x is:

~~~text
r = A*x - b
||r||_infinity = max_i abs(r[i])
~~~

A small residual means x nearly satisfies the equations. It **does not guarantee** x is close to the true mathematical solution if A is severely ill-conditioned. A tiny perturbation in b can cause a huge shift in x.

Therefore a good report records status, estimated rank, pivots, and residual. For high-precision needs, add condition/scale checks where possible.

## 14. Rectangular Matrices and Edge Cases

### Underdetermined System (m<n)

Two equations in three unknowns **cannot have a unique solution** over real numbers if both are independent: rank≤m<n. It can have **no solution or infinitely many solutions**. The dependent example in Section 5 has infinitely many solutions.

### Overdetermined System (m>n)

The system may have no solution if equations contradict; if consistent and `rankA=n`, it has a **unique solution**. If consistent yet rank<n, infinitely many solutions.

### All-Zero Rows

A row `0 0 ... 0 | 0` adds no constraint. A row `0 0 ... 0 | c` with c nonzero is a contradiction. Always check the **right-hand side** before concluding from an all-zero coefficient row.

### No Equations (m=0)

If n>0 unknowns remain, there are no constraints so infinitely many solutions exist; an all-zero particular solution can be returned. If m=n=0, the zero-unknown space has exactly one empty tuple, so `[]` is unique by algebraic convention.

### No Unknowns (n=0)

Every equation becomes `0=b[i]`. If all b[i]=0, the empty tuple `[]` is unique. If any b[i] is nonzero, no solution exists. Passing n explicitly allows the program to handle these cases.

### Non-Rectangular Input

If a row has column count ≠ n, the system lacks a consistent m×n matrix representation. The Java code throws `IllegalArgumentException` rather than zero-padding or reading out of bounds.

### Non-Finite Data

`NaN` and `Infinity` are not valid finite real coefficients in this model. The code rejects them to prevent undefined pivot ordering or NaN propagation during elimination.

## 15. Comparison with Other Solvers

| Method | Suitable when | Notes |
| --- | --- | --- |
| Direct substitution | Very small systems or special structure | Does not generalize for large n |
| Cramer's rule | Tiny nonsingular square systems, theoretical study | Needs determinants; unsuitable for large n |
| Gaussian elimination + pivot | Small/medium dense systems, single RHS | O(N³), requires near-zero handling |
| Gauss–Jordan | Want RREF, easy general-solution readout | Eliminates both above and below |
| LU with pivoting | Multiple RHS with same A | Factor once, solve two triangular systems |
| QR | Least squares, near-full-rank overdetermined systems | Generally more stable than normal equations |
| SVD | Rank, near-singular systems, minimum-norm solutions | Higher cost, provides singular-value info |
| Cholesky | Symmetric positive-definite A | Requires A to satisfy SPD conditions |
| Elimination modulo p | Systems over finite fields mod prime | Uses modular inverses, not double |
| Rational elimination | Exact rational solutions required | Numerators/denominators can grow huge |

### Least Squares Is Not Solving Ax=b Exactly

If m>n and the system is inconsistent, one can find x minimizing the **sum of squared residuals**. That is the **least squares** problem, different from “does there exist x such that Ax=b exactly”.

This lesson's code returns `NO_SOLUTION` for inconsistent systems; it **does not** return a least-squares solution. Do not confuse a residual-minimizing approximation with an exact solution to the original system.

### Matrix Inversion Is Not the Default Choice

For square nonsingular A, x=A⁻¹b algebraically. However, computing the entire inverse matrix just to solve one RHS usually does more work and can introduce extra error compared to solving directly via Gaussian/LU.

## 16. Common Programming Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dividing by zero diagonal entry | NaN/Infinity | Pivot and swap rows |
| Choosing smallest-magnitude pivot | Amplifies error | Choose largest in uneliminated column |
| Using pivot after row swap without updating reference | Wrong elimination | Swap rows first then read pivot |
| Failing to transform column b | Changes the system | Eliminate RHS as well |
| Column loop stopping at n−1 when updating rows | Skips RHS | `j <= n` |
| Setting `factor = aug[pivot]/aug[r]` | Inverted elimination factor | `aug[r][col]/aug[pivot][col]` |
| Incrementing pivot row when column is all zero | Wrong rank and solution | Increment rank only when a pivot is found |
| Treating a pivotless column as no solution | Misses free variables | Check rank and contradictory rows |
| Checking only rankA<n and concluding infinite | System might be inconsistent | Check rankAug first |
| Solving only square systems | Fails for m≠n | Track m,n separately |
| Assuming pivotColumns=[0,1,...] | Wrong when columns skipped | Store pivot column indices |
| Setting free variables to 0 and claiming unique | Misinterpretation | Return INFINITE status |
| Forgetting back substitution from last pivot | Uses unknown variables | Iterate pivots bottom-up |
| Failing to check empty inputs | Index errors | Pass unknown count explicitly |
| Using `==0` on double without policy | Error-sensitive | Set meaningful tolerance/scale |
| Using absolute epsilon regardless of scale | Wrong rank classification | Note limits; consider relative/QR/SVD |
| Scaling each row mid-elimination without adjusting threshold | Wrong threshold checks | Track scaling if applied |
| Confusing small residual with accurate solution | Conditioning mistake | Check sensitivity |
| Using `int` for general coefficient matrices | Cannot store reals | Use double or domain-appropriate rationals |
| Swapping columns and forgetting to unpermute variables | Solution returned in wrong order | Track permutation |
| Using ordinary division modulo p | Wrong in finite field | Multiply by modular inverse |
| Calling inconsistent systems least squares | Changes the problem | Distinguish exact/approx |
| Not checking solution against original system | Hard-to-spot bugs | Compute residual on original A,b |

## 17. Testing and Independent Oracles

### Standard Cases to Include

| System type | Data | Result |
| --- | --- | --- |
| Full-rank 3×3 | 2x+y−z=8; −3x−y+2z=−11; −2x+y+2z=−3 | UNIQUE: (2,3,−1) |
| Zero leading pivot | 0x+2y=4; x+y=3 | UNIQUE: (1,2), needs row swap |
| Consistent dependent | x+2y−z=3; 2x+4y−2z=6 | INFINITE, particular (3,0,0) |
| Contradictory dependent | x+2y−z=3; 2x+4y−2z=7 | NO_SOLUTION |
| Overdetermined | x+y=3; 2x+2y=6; x−y=1 | UNIQUE (2,1) |
| All zeros and b=0 | Two zero rows, two unknowns | INFINITE |
| Zero unknowns, b=0 | n=0 | UNIQUE [] |
| Zero unknowns, b has 1 | n=0 | NO_SOLUTION |
| No equations, n=2 | m=0 | INFINITE |

### 2×2 Determinant Oracle

With:

~~~text
A=[ a b ]
  [ c d ]

det(A) = a*d - b*c
~~~

Over **exact** real numbers, a 2×2 system has a unique solution when det(A)≠0. With det(A)=0 and b constructed from a known vector, the system is always **consistent** yet non-unique.

The test generates b=A·(2,−1) over all 5⁴=625 matrices with integer entries from −2 to 2. When det≠0, the unique solution must be (2,−1). When det=0, infinitely many solutions exist and the algorithm's particular solution must satisfy the system. This oracle is structurally independent of Gaussian elimination.

### Property Tests

1. Returned solution must have exactly n components when consistent.
2. If UNIQUE, rankA=rankAug=n.
3. If INFINITE, rankA=rankAug<n and there are n−rankA free variables.
4. If NO_SOLUTION, rankAug>rankA.
5. `pivotColumns` strictly increasing, no duplicates, in [0,n).
6. Pivot count at most min(m,n).
7. Result independent of row permutations in **exact arithmetic**; in double small differences may occur.
8. Appending a `0=0` row does not change the solution set.
9. Multiplying an equation by a nonzero scalar preserves the mathematical solution set, though absolute epsilon can alter numerical classification.
10. If b=A·xKnown and A has full column rank, solution must be close to xKnown.
11. Compute `||Ax−b||∞` using original data; do not check only the eliminated matrix.
12. With an obvious `0=c` row (c nonzero), must classify NO_SOLUTION.
13. If rows are swapped before a zero pivot, solution must match the original system.
14. Test m<n, m=n, m>n, m=0, and n=0.
15. Test near-singular systems and multiple data scales, interpreting epsilon-induced shifts.
16. Verify inputs with `NaN`, `Infinity`, or mismatched column counts are rejected.

### Do Not Rely Only on Stdout

Double arithmetic can print nicely to four decimal places even when the residual is not small. Hence the program checks the **residual separately** against the original system. Similarly, looking at one particular solution does not distinguish UNIQUE from INFINITE; read status/rank as well.

## 18. When Exact Solutions or Other Number Models Are Needed

### Exact Rational Numbers

If coefficients are small integers and the problem demands **exact** fractional solutions, one can use BigInteger numerator/denominator fractions reduced by gcd. Elimination steps stay the same while replacing double division with fraction division.

In trade, numerator/denominator sizes can grow rapidly; consider fraction-free elimination (e.g., Bareiss under suitable conditions) or computer algebra algorithms.

### Systems Modulo a Prime

For systems over the field F_p, every nonzero pivot has a modular inverse mod p. Elimination steps are similar, using **modular multiplicative inverse** for division. You cannot take double code and cast when solving in F_p; rank rules, solution counts, and the base field must be kept distinct.

### Least Squares and Matrix Factorizations

To optimize residual error for an inconsistent Ax=b, switch to least squares, usually via QR/SVD. For stable rank detection on near-singular data, SVD gives singular values and far more meaningful rank thresholds than an absolute epsilon on single pivots.

The goal of Gaussian elimination here is **solving linear systems via row operations**, not automatically solving every geometric approximation, regression, or sparse large-scale optimization problem.

## 19. Practice Exercises

1. Write the augmented matrix of a two-equation, two-unknown system.
2. State the three row operations that preserve the solution set.
3. Trace elimination of the first column for the 3-equation system in Section 4.
4. Explain why rows must be swapped when the initial pivot is 0.
5. Find the pivot with largest absolute value in a column with entries −3,2,−2.
6. Complete eliminating the 3×3 system to row echelon form.
7. Back-substitute from the last row and verify (2,3,−1).
8. Solve 0x+2y=4; x+y=3 using a row swap.
9. Implement `partialPivot` using row swaps only.
10. Implement `gaussianForwardElimination` updating the right-hand side.
11. Implement `backSubstitution` using `pivotColumns`.
12. Construct a system skipping column x while having pivots in y,z.
13. Find the general solution of x+2y−z=3.
14. For x+2y−z=3; 2x+4y−2z=7, prove inconsistency.
15. Distinguish rank(A) and rank([A|b]).
16. Construct an m>n system with a unique solution.
17. Construct an m<n system with infinitely many solutions.
18. Construct an m<n system with no solution.
19. Explain why row 0=0 does not affect solutions.
20. Explain why row 0=5 is a contradiction.
21. Implement reading rectangular matrix input and verifying each row has exactly n coefficients.
22. Return a particular solution when free variables exist, explicitly noting non-uniqueness.
23. Compute a null space basis for x+2y−z=3.
24. Try m=0,n=2 and explain why infinitely many solutions exist.
25. Try m>0,n=0 with all b=0 and with a nonzero b entry.
26. Implement `residualInfinity` on original A,b.
27. Check the 2×2 determinant as an independent oracle for Gaussian elimination.
28. Generate 625 2×2 matrices with entries from −2 to 2; verify 496 nonsingular and 129 singular.
29. Construct a near-singular system with determinant 10^−12 and observe how epsilon affects rank.
30. Scale an entire equation by 10^−12 and analyze the risk of absolute epsilon.
31. Compare partial pivoting against no pivoting on a zero leading pivot.
32. Find an ill-conditioned system with small residual yet very sensitive solution.
33. State differences between Gaussian elimination and Gauss–Jordan.
34. Explain how column swaps in complete pivoting alter unknown ordering.
35. Explain why LU is helpful for multiple RHS sharing A.
36. Distinguish exact Ax=b solving from least squares on inconsistent systems.
37. Describe how to solve systems modulo a prime using modular inverses.
38. Describe benefits and costs of BigInteger fractions.
39. Prove O(N³) time for Gaussian elimination on a square N×N matrix.
40. Write a property test verifying reordering equations preserves the solution set.
41. Try NaN/Infinity or ragged matrices and confirm the API rejects them.
42. Explain why one should not compute A⁻¹ just to solve a single RHS.

## 20. Checklist and Summary

Before applying Gaussian elimination:

- Clearly separated **m equations, n unknowns, and augmented matrix [A|b]**?
- Does every row operation update the right-hand side b?
- When choosing a pivot, inspected unused rows and selected the **largest magnitude** in the column?
- If a column has no pivot, **skipped the column** rather than immediately concluding no solution?
- Stored **pivotColumns** to back-substitute properly when free variables exist?
- Checked rows `0...0 | c` with nonzero c to detect inconsistency?
- Distinguished `rankA<rankAug`, `rankA=rankAug=n`, `rankA=rankAug<n`?
- If INFINITE, clearly stated the returned vector is only a **particular solution**?
- Handled m<n, m>n, all-zero systems, m=0, and n=0?
- Noted **epsilon** is an approximation threshold, not a mathematical theorem?
- Guarded against overflow/NaN/Infinity in floating-point steps and computed residual on original system?
- Verified via an independent oracle or direct substitution?
- If the problem requires high precision / modulo arithmetic, chosen an appropriate number model?

**Conclusion:** Gaussian elimination relies on solution-preserving row operations, chooses **pivots** to eliminate lower coefficients, and uses **back substitution** to compute solutions. Partial pivoting swaps rows to avoid zero pivots and improve numerical stability. By the ranks of A and the augmented matrix [A|b], a system has **no solution**, a **unique solution**, or **infinitely many solutions**. For a square N×N matrix, standard dense elimination takes **O(N³) time and O(N²) space**. In `double` implementations, always separate exact-algebra theorems from epsilon-based rank estimation; for near-singular systems, interpret results cautiously and consider more stable numerical methods.

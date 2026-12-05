# Systems of linear equations and augmented matrices

A system of linear equations describes multiple conditions simultaneously constraining a set of unknowns. Instead of solving each equation separately, we can collect all coefficients and constants into a matrix structure. The **augmented matrix** holds both the coefficient matrix and the right-hand side, allowing Gaussian elimination to be performed systematically.

Through elementary row operations, we reduce the system to row echelon form or reduced row echelon form while preserving the solution set. The positions of the leading entries (pivots) indicate which unknowns are determined and which are free; a row of the form \(0= c\) with \(c\ne0\) indicates that the system has no solution. The concepts of matrix rank and number of unknowns allow classifying the system as having a unique solution, infinitely many solutions, or no solution.

## 1. Systems of linear equations

### 1.1. Linear equations

A linear equation in n unknowns has the form:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n=b,
\]

where \(a_1,\ldots,a_n\) and b are known coefficients; \(x_1,\ldots,x_n\) are the unknowns.

The unknowns appear only to the first power and are not multiplied together. Example:

\[
2x+3y-z=7
\]

is a linear equation. The equation \(xy+z=4\) is nonlinear because it has a product of two unknowns; \(x^2+y=3\) is nonlinear because it has a square of an unknown.

### 1.2. System of m equations, n unknowns

A linear system consisting of m equations in n unknowns:

\[
\begin{cases}
a_{11}x_1+a_{12}x_2+\cdots+a_{1n}x_n=b_1,\\
a_{21}x_1+a_{22}x_2+\cdots+a_{2n}x_n=b_2,\\
\qquad\vdots\\
a_{m1}x_1+a_{m2}x_2+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

A solution of the system is a tuple \((x_1,\ldots,x_n)\) that simultaneously satisfies all m equations.

### 1.3. Three possibilities for solutions

A linear system over the real numbers can:

- **Have no solution:** no tuple of values satisfies all equations.
- **Have a unique solution:** only one tuple of values satisfies the system.
- **Have infinitely many solutions:** many tuples of values satisfy the system, usually described using one or more free parameters.

There is no case where a linear system has exactly two, three, or a finite number greater than one of solutions. If there are two distinct solutions, then every appropriate affine combination of them also produces solutions, leading to infinitely many solutions.

### 1.4. Modeling example

A store sells two types of products. Let x and y be the quantities sold. If the total number of products is 30 and the total value is 240 thousand VND, at prices of 10 and 6 thousand VND respectively, we have:

\[
\begin{cases}
x+y=30,\\
10x+6y=240.
\end{cases}
\]

The system of equations represents two constraints that must be satisfied simultaneously.

## 2. Writing the system in matrix form

### 2.1. Coefficient matrix

From the system of m equations in n unknowns, take the coefficients of each unknown in exact order to form the matrix:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}.
\]

A has m rows and n columns, so its dimensions are \(m\times n\).

### 2.2. Vector of unknowns and constant vector

Collect the unknowns into a column vector:

\[
\mathbf{x}=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
\]

and the right-hand side constants into:

\[
\mathbf{b}=
\begin{bmatrix}
b_1\\b_2\\\vdots\\b_m
\end{bmatrix}.
\]

### 2.3. Matrix form

The entire system can be written compactly:

\[
\boxed{A\mathbf{x}=\mathbf{b}.}
\]

The matrix multiplication \(A\mathbf{x}\) produces the vector consisting of the left-hand side of each equation. Therefore the matrix equation is equivalent to the original system.

### 2.4. Augmented matrix

Append the constant vector to the right of the coefficient matrix:

\[
\boxed{
[A\mid\mathbf{b}]
=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}&\mid&b_1\\
a_{21}&a_{22}&\cdots&a_{2n}&\mid&b_2\\
\vdots&\vdots&\ddots&\vdots&\mid&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}&\mid&b_m
\end{bmatrix}.
}
\]

The augmented matrix has m rows and \(n+1\) columns. The vertical bar merely separates the coefficient columns from the constant column; it is not an operation.

### 2.5. Example of forming an augmented matrix

Given the system:

\[
\begin{cases}
2x+y=5,\\
x-y=1.
\end{cases}
\]

Coefficient matrix:

\[
A=\begin{bmatrix}2&1\\1&-1\end{bmatrix},
\qquad
\mathbf b=\begin{bmatrix}5\\1\end{bmatrix}.
\]

Augmented matrix:

\[
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right].
\]

Each row corresponds to an equation; the first two columns are the coefficients of x and y respectively, and the last column is the right-hand side.

## 3. Elementary row operations

### 3.1. Three allowed operations

We can perform three types of elementary row operations:

1. **Swap two rows:** \(R_i\leftrightarrow R_j\).
2. **Multiply a row by a nonzero number:** \(R_i\leftarrow cR_i\), with \(c\ne0\).
3. **Add a multiple of one row to another row:** \(R_i\leftarrow R_i+cR_j\).

These operations are called elementary row operations.

### 3.2. Why are solutions preserved?

- Swapping two equations does not change the conditions to be satisfied.
- Multiplying both sides of an equation by a nonzero number produces an equivalent equation.
- Adding a multiple of one equation to another produces an equivalent system, because the operation can be reversed by subtracting that multiple back.

Since every operation is invertible, the solution set of the system does not change.

### 3.3. Applying to the augmented matrix

When working with the augmented matrix, the operation must be applied to the **entire row**, including the constant column. If only the coefficients are transformed while ignoring the last column, the system of equations has been altered.

### 3.4. Operations that must not be used arbitrarily

Do not divide a row by 0. Also do not perform column operations as if they preserved the same system of equations: swapping coefficient columns typically corresponds to swapping the roles or order of variables, while operating on the constant column can change the right-hand side.

Reordering variable columns can still be used if the corresponding permutation of unknowns is recorded simultaneously, but that is a change of representation requiring careful tracking, not an elementary row operation in the Gaussian elimination algorithm.

## 4. Echelon form and pivots

### 4.1. Row echelon form

A matrix is in row echelon form (REF) if:

- All rows consisting entirely of 0s lie below rows with nonzero elements.
- The first nonzero element of each nonzero row (the pivot) lies to the right of the pivot of the row above it.
- All elements below each pivot are equal to 0.

Example:

\[
\begin{bmatrix}
1&2&-1&\mid&3\\
0&1&4&\mid&2\\
0&0&0&\mid&0
\end{bmatrix}
\]

is in row echelon form.

### 4.2. Pivot

A pivot is the leading nonzero element of a row in echelon form. A column containing a pivot is called a pivot column.

Pivots help identify basic unknowns. A column that does not contain a pivot corresponds to a free unknown, if the system is consistent.

### 4.3. Matrix rank

The rank of a matrix A, denoted \(\operatorname{rank}(A)\), is the number of pivots in the echelon form of A. Rank does not change under elementary row operations.

Rank indicates the number of linearly independent equations in the system after eliminating dependent equations.

### 4.4. Reduced row echelon form

A matrix is in reduced row echelon form (RREF) if it satisfies the conditions of REF and additionally:

- Every pivot equals 1.
- In a column containing a pivot, all other elements equal 0, both above and below the pivot.

Example:

\[
\begin{bmatrix}
1&0&2&\mid&4\\
0&1&-3&\mid&1\\
0&0&0&\mid&0
\end{bmatrix}.
\]

The RREF of a matrix is unique, even though there are many different sequences of row operations to reach it.

## 5. Gaussian elimination

### 5.1. Objective

Gaussian elimination uses row operations to bring the augmented matrix to echelon form. Then we solve from the last row upward (back substitution).

General steps:

1. Choose a nonzero pivot in the column under consideration.
2. If necessary, swap rows to bring the pivot to the current position.
3. Use the pivot to eliminate the elements below it.
4. Move to the next column and row.
5. Continue until no pivots remain or all rows have been processed.
6. Check for contradictory rows, then use back substitution to find the solution.

### 5.2. Complete example

Solve the system:

\[
\begin{cases}
2x+y=5,\\
x-y=1.
\end{cases}
\]

Initial augmented matrix:

\[
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right].
\]

Swap the two rows:

\[
R_1\leftrightarrow R_2
\quad\Longrightarrow\quad
\left[
\begin{array}{cc|c}
1&-1&1\\
2&1&5
\end{array}
\right].
\]

Eliminate the element 2 below the pivot:

\[
R_2\leftarrow R_2-2R_1
\]

\[
\Longrightarrow
\left[
\begin{array}{cc|c}
1&-1&1\\
0&3&3
\end{array}
\right].
\]

Divide the second row by 3:

\[
R_2\leftarrow\frac13R_2
\quad\Longrightarrow\quad
\left[
\begin{array}{cc|c}
1&-1&1\\
0&1&1
\end{array}
\right].
\]

The matrix is now in echelon form. It corresponds to:

\[
\begin{cases}
x-y=1,\\
y=1.
\end{cases}
\]

Back substitution:

\[
y=1,\qquad x-1=1\Rightarrow x=2.
\]

Unique solution:

\[
\boxed{(x,y)=(2,1).}
\]

### 5.3. Gaussian elimination without normalizing pivots

During elimination, it is not mandatory to divide a pivot to make it 1. We can keep a pivot different from 1 and only eliminate the elements below it. This approach sometimes avoids intermediate fractions.

## 6. Gauss–Jordan elimination

### 6.1. Difference from Gaussian elimination

Gaussian elimination reduces the matrix to REF and uses back substitution. Gauss–Jordan elimination continues by eliminating the elements above the pivots as well, while normalizing pivots to 1 to reach RREF.

### 6.2. Continuing the example

From the echelon matrix:

\[
\left[
\begin{array}{cc|c}
1&-1&1\\
0&1&1
\end{array}
\right],
\]

eliminate the element -1 above the second pivot:

\[
R_1\leftarrow R_1+R_2.
\]

We obtain:

\[
\left[
\begin{array}{cc|c}
1&0&2\\
0&1&1
\end{array}
\right].
\]

This is RREF. Reading directly:

\[
x=2,\qquad y=1.
\]

### 6.3. When to use each method?

| Method | Intermediate result | How to read the solution |
|---|---|---|
| Gaussian elimination | Echelon form REF | Back substitution |
| Gauss–Jordan | Reduced row echelon form RREF | Directly read the relations between unknowns |

Gaussian elimination generally takes fewer operations when only a solution is needed. Gauss–Jordan is convenient when reduced form, parametric solution representation, or rank is needed.

## 7. Inconsistent systems

### 7.1. Contradictory row

If the elimination process produces a row of the form:

\[
\begin{bmatrix}
0&0&\cdots&0&\mid&c
\end{bmatrix},
\qquad c\ne0,
\]

then that row represents:

\[
0=c.
\]

This is a contradiction, so the system has no solution.

### 7.2. Example

Consider:

\[
\begin{cases}
x+y=2,\\
2x+2y=5.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{cc|c}
1&1&2\\
2&2&5
\end{array}
\right].
\]

Perform:

\[
R_2\leftarrow R_2-2R_1
\]

yielding:

\[
\left[
\begin{array}{cc|c}
1&1&2\\
0&0&1
\end{array}
\right].
\]

The last row corresponds to \(0=1\), so there is no solution.

### 7.3. Geometry

In the plane, each linear equation in two unknowns usually represents a line. Two distinct parallel lines do not intersect, corresponding to a system with no solution. If they coincide, the system has infinitely many solutions; if they intersect at a single point, the system has a unique solution.

## 8. Systems with infinitely many solutions and free unknowns

### 8.1. Pivot columns and non-pivot columns

In echelon form:

- An unknown corresponding to a pivot column is a **basic variable**.
- An unknown corresponding to a non-pivot column is a **free variable**.

For a consistent system, we can assign arbitrary values to the free unknowns and then compute the basic unknowns in terms of them.

### 8.2. Example

Consider the system:

\[
\begin{cases}
x+2y-z=1,\\
2x+4y-2z=2.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{ccc|c}
1&2&-1&1\\
2&4&-2&2
\end{array}
\right].
\]

Eliminate the second row:

\[
R_2\leftarrow R_2-2R_1
\]

giving:

\[
\left[
\begin{array}{ccc|c}
1&2&-1&1\\
0&0&0&0
\end{array}
\right].
\]

Remaining equation:

\[
x+2y-z=1.
\]

Column x is a pivot column; y and z are free unknowns. Set:

\[
y=s,\qquad z=t.
\]

Then:

\[
\boxed{x=1-2s+t,\quad y=s,\quad z=t,}
\]

with \(s,t\in\mathbb R\).

The system has infinitely many solutions, described by two free parameters.

### 8.3. Writing in vector form

The general solution in the example above can be written:

\[
\begin{bmatrix}x\\y\\z\end{bmatrix}
=
\begin{bmatrix}1\\0\\0\end{bmatrix}
+s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix}.
\]

Vector form separates a particular solution from the directions that can vary while still satisfying the system.

## 9. Rank criterion for classifying solutions

### 9.1. Rank of the coefficient matrix and augmented matrix

Let:

\[
r_A=\operatorname{rank}(A),
\qquad
r_{[A|b]}=\operatorname{rank}([A|b]).
\]

By the Rouché–Capelli theorem, the system \(A\mathbf x=\mathbf b\) has a solution if and only if:

\[
\boxed{
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b]).
}
\]

If the two ranks differ, the constant column introduces a pivot in a position that cannot be produced by the coefficient columns, corresponding to a contradictory row after elimination.

### 9.2. Unique solution

With n unknowns, the system has a unique solution when:

\[
\boxed{
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])
=n.
}
\]

Then every variable column has a pivot, and no free unknowns remain.

### 9.3. Infinitely many solutions

The system has infinitely many solutions when:

\[
\boxed{
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])
<n.
}
\]

The system is consistent, but has at least one variable column without a pivot, so there are free unknowns.

### 9.4. No solution

The system has no solution when:

\[
\boxed{
\operatorname{rank}(A)
<\operatorname{rank}([A\mid\mathbf b]).
}
\]

### 9.5. Classification table

| Condition | Conclusion |
|---|---|
| \(r_A\ne r_{[A|b]}\) | No solution |
| \(r_A=r_{[A|b]}=n\) | Unique solution |
| \(r_A=r_{[A|b]}<n\) | Infinitely many solutions |

This condition applies to finite linear systems over a field, such as \(\mathbb R\) or \(\mathbb Q\).

## 10. Homogeneous systems

### 10.1. Definition

A homogeneous linear system has the form:

\[
\boxed{A\mathbf x=\mathbf0.}
\]

All right-hand side constants are equal to 0.

### 10.2. Always has a solution

The zero vector:

\[
\mathbf x=\mathbf0
\]

is always a solution. This is called the trivial solution.

Because a homogeneous system is always consistent, it cannot have no solution.

### 10.3. Nontrivial solutions

The system has a solution other than the zero vector if and only if:

\[
\operatorname{rank}(A)<n.
\]

That is, there is at least one free unknown.

### 10.4. Solution space and dimension

The solution set of a homogeneous system forms a subspace of \(\mathbb R^n\), called the solution space or null space:

\[
\mathcal N(A)=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}.
\]

By the rank–nullity theorem:

\[
\boxed{
\dim\mathcal N(A)=n-\operatorname{rank}(A).
}
\]

This dimension is also precisely the number of free unknowns in echelon form.

## 11. Matrix equations and inverse matrices

### 11.1. Square matrix case

If A is an \(n\times n\) square matrix and is invertible, the system:

\[
A\mathbf x=\mathbf b
\]

has the unique solution:

\[
\boxed{\mathbf x=A^{-1}\mathbf b.}
\]

Equivalent conditions for invertibility:

- \(\det(A)\ne0\).
- \(\operatorname{rank}(A)=n\).
- The columns of A are linearly independent.
- The homogeneous system \(A\mathbf x=\mathbf0\) has only the trivial solution.

### 11.2. Why shouldn't the inverse always be computed?

In theory, \(A^{-1}\mathbf b\) is a compact expression. In numerical computation, we usually solve the system using Gaussian elimination or matrix factorization instead of explicitly computing the inverse:

- Computing the inverse usually requires extra operations.
- Rounding errors may increase.
- If multiple systems with the same matrix A need to be solved, an LU decomposition can be reused efficiently.

Therefore, the inverse expression is useful for theory; system-solving algorithms usually use elimination or factorization.

### 11.3. Singular square systems

If A is square but \(\det(A)=0\), the system does not have a unique solution. It may have no solution or infinitely many solutions, depending on vector b. Consistency must be checked using row reduction or matrix rank.

## 12. Procedure for solving a system using an augmented matrix

A practical procedure:

1. **Order the unknowns:** choose an order \(x_1,\ldots,x_n\) and keep it consistent.
2. **Write each equation in the same order:** insert a 0 coefficient for any unknown that does not appear.
3. **Form the augmented matrix:** place the constant column at the end.
4. **Row reduce:** use the three elementary operations, acting on the entire last column as well.
5. **Check for contradictions:** look for a row with all 0s in the coefficient part but a nonzero constant.
6. **Identify pivots:** record the pivot columns and free unknowns.
7. **Solve:** back substitute from REF or read from RREF.
8. **Write the general solution:** use parameters for each free unknown if any exist.
9. **Substitute to check:** plug the solution back into the original system to verify that every equation holds.

### 12.1. Gaussian elimination pseudocode

~~~text
input: augmented matrix M with m rows and n variable columns
pivot_row = 0

for col from 0 to n - 1:
    find a row r >= pivot_row with M[r, col] != 0
    if no such row:
        continue
    swap M[r] and M[pivot_row]

    for each row i > pivot_row:
        factor = M[i, col] / M[pivot_row, col]
        M[i] = M[i] - factor * M[pivot_row]

    pivot_row = pivot_row + 1
    if pivot_row == m:
        break

check for a row [0 ... 0 | c] with c != 0
if found:
    report no solution
otherwise:
    identify pivot and free columns
    solve by back substitution
~~~

The pseudocode omits details about numerical errors; in a real-number implementation, more stable pivot selection is needed.

## 13. Pivot selection and numerical computation

### 13.1. Zero pivot

If the candidate pivot element is equal to 0, we need to look for a row below with a nonzero element in the same column to swap upward. If none exists, move to the next column; that column does not produce a pivot at the current step.

### 13.2. Small pivot

In floating-point arithmetic, a very small pivot can cause division to produce large errors. A common strategy is **partial pivoting**: in the column under consideration, select the element with the largest absolute value among the remaining rows and swap that row upward.

### 13.3. Exact arithmetic and floating-point arithmetic

For systems with small integer or rational coefficients, exact fractional arithmetic can be used to avoid rounding errors. For large matrices using real numbers, results can be affected by floating-point errors and matrix conditioning.

Do not conclude that a row is a zero row solely because values are very small due to rounding. A principled tolerance threshold or numerically stable algorithm should be used.

### 13.4. Pivoting does not change the solution

Swapping rows is an elementary operation, so choosing a different pivot row does not change the solution set in exact arithmetic. Partial pivoting merely chooses a numerically better computation order.

## 14. Applications of linear systems

### 14.1. Resource balancing

In a computer system, unknowns can be used to represent the number of tasks allocated to servers. Equations represent total load, capacity limits, or resource requirements. The solution shows allocations that simultaneously satisfy the linear constraints.

### 14.2. Flow networks and flow conservation

In a network, at an intermediate node, total incoming flow equals total outgoing flow if there is no source or sink at that node. Conservation conditions form a system of linear equations.

### 14.3. Electrical circuit analysis

Kirchhoff's laws for current and voltage produce linear equations in terms of branch currents or voltages, when the elements and constitutive relations are linear.

### 14.4. Interpolation and polynomial fitting

A polynomial:

\[
p(t)=c_0+c_1t+\cdots+c_kt^k
\]

has unknown coefficients \(c_i\). Each data pair \((t_j,y_j)\) produces an equation:

\[
c_0+c_1t_j+\cdots+c_kt_j^k=y_j.
\]

Collecting multiple data points forms a linear system to find the coefficients.

### 14.5. Graphics and coordinate transformations

Linear transformations in computer graphics, geometry, and signal processing are represented by matrix multiplication. Finding unknown coordinates or parameters can lead to solving a linear system.

## 15. Common mistakes

- **Misordering columns:** each column must correspond to the same unknown in every row.
- **Omitting 0 coefficients:** if an equation lacks a certain unknown, 0 must still be written in the corresponding column.
- **Forgetting the constant column:** the augmented matrix must include the right-hand side.
- **Transforming only the coefficient part:** every row operation must be applied to the constant column as well.
- **Dividing a row by 0:** a row may only be multiplied by a nonzero scalar.
- **Confusing REF with RREF:** REF only eliminates below pivots; RREF also normalizes and eliminates above pivots.
- **Concluding no solution merely because a pivot is missing:** a non-pivot column can yield a free unknown; look for a contradictory row.
- **Ignoring row \(0=0\):** this row is redundant and creates no new constraint.
- **Ignoring row \(0=c\):** if \(c\ne0\), the system has no solution.
- **Assuming a square system always has a unique solution:** an invertible coefficient matrix is required.
- **Confusing the number of equations with the number of solutions:** the numbers of equations and unknowns alone do not determine the number of solutions.
- **Not writing parameters for free unknowns:** the general solution must describe all possibilities.
- **Using the inverse for every system:** the matrix may not be square or invertible.
- **Ignoring floating-point errors:** very small pivots can make numerical results unstable.
- **Not substituting to check:** the solution found must satisfy the original system of equations.

## 16. Self-check

1. What is the general form of a linear equation in n unknowns?
2. How is a system of m equations in n unknowns written in matrix form?
3. What are the dimensions of the augmented matrix?
4. What are the three elementary row operations?
5. Why do elementary row operations preserve the solution set?
6. What do pivots and pivot columns mean?
7. Distinguish row echelon form REF from reduced row echelon form RREF.
8. What does a row of the form \([0\ \cdots\ 0\mid c]\), \(c\ne0\), indicate?
9. When does a system have infinitely many solutions?
10. State the rank criterion for a system to have a solution.
11. What solution does a homogeneous system always have?
12. What is the dimension of the solution space of \(A\mathbf x=\mathbf0\)?
13. When can \(\mathbf x=A^{-1}\mathbf b\) be used?
14. Why is partial pivoting useful in floating-point computation?

**Suggested answers:**

1. \(a_1x_1+\cdots+a_nx_n=b\).
2. \(A\mathbf x=\mathbf b\).
3. \(m\times(n+1)\).
4. Swap two rows; multiply a row by a nonzero number; add a multiple of one row to another row.
5. Each operation is invertible and equivalent to transforming equations.
6. A pivot is a leading nonzero entry; pivot columns identify basic unknowns.
7. REF has pivots shifted to the right and elements below them equal to 0; RREF also has pivots equal to 1 and each pivot is the unique nonzero element in its column.
8. Contradiction \(0=c\), so the system has no solution.
9. When the system is consistent and rank is less than the number of unknowns, i.e., there is at least one free unknown.
10. The system has a solution when \(\operatorname{rank}(A)=\operatorname{rank}([A\mid b])\).
11. The trivial solution \(\mathbf x=\mathbf0\).
12. \(n-\operatorname{rank}(A)\).
13. When A is square and invertible.
14. Choosing a pivot with larger absolute value helps limit error amplification from dividing by a very small number.

## 17. Connections to subsequent topics

The augmented matrix is a compact way to represent a linear system and allows using row operations to solve it without changing the solution set. Echelon form helps find pivots and back-substitute; reduced row echelon form allows directly reading the solution and free parameters.

Matrix rank classifies a system as having no solution, a unique solution, or infinitely many solutions. For a homogeneous system, the solutions form a subspace whose dimension equals the number of unknowns minus the rank. These ideas form the foundation for vector spaces, linear independence, inverse matrices, matrix factorizations, optimization, and numerical algorithms in computer science.

# Consistency, no-solution, and unique-solution conditions

A system of linear equations can have exactly one solution, infinitely many solutions, or no solution. Counting the number of equations and the number of unknowns is not enough to conclude which case the system falls into. We must examine the linear relationships among the rows of the coefficient matrix and the constant column.

The central tools are **matrix rank** and the Rouché–Capelli theorem. For the system \(A\mathbf{x}=\mathbf{b}\), the theorem states that the system has a solution when the rank of the coefficient matrix equals the rank of the augmented matrix. If the system has a solution, comparing that rank with the number of unknowns indicates whether the solution is unique or there are infinitely many solutions.

This topic belongs to the Matrices and Linear Systems chapter of COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. It helps learners convert a system of equations into a matrix model, use Gaussian elimination to determine the solution structure, and interpret results in problems such as flow balancing, resource allocation, data recovery, and solving linear models.

## Learning objectives

After this lesson, learners can:

- Write a system of linear equations in the form \(A\mathbf{x}=\mathbf{b}\).
- Identify the coefficient matrix and the augmented matrix.
- Explain matrix rank via the number of pivots or the number of nonzero rows in echelon form.
- State and apply the Rouché–Capelli theorem.
- Distinguish systems with no solution, a unique solution, and infinitely many solutions.
- Use Gaussian elimination to find solutions and identify free unknowns.
- Explain the number of degrees of freedom of the solution set via \(n-\operatorname{rank}(A)\).
- Separately analyze homogeneous systems and square systems via the determinant.
- Recognize the geometric meaning of the three solution cases.

## 1. Matrix representation of linear systems

A system of m linear equations in n unknowns \(x_1,\ldots,x_n\) has the form:

\[
\begin{cases}
a_{11}x_1+a_{12}x_2+\cdots+a_{1n}x_n=b_1\\
a_{21}x_1+a_{22}x_2+\cdots+a_{2n}x_n=b_2\\
\vdots\\
a_{m1}x_1+a_{m2}x_2+\cdots+a_{mn}x_n=b_m
\end{cases}
\]

Collect the coefficients into a matrix:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}
\]

Vector of unknowns:

\[
\mathbf{x}=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
\]

Constant vector:

\[
\mathbf{b}=
\begin{bmatrix}
b_1\\b_2\\\vdots\\b_m
\end{bmatrix}
\]

Then the entire system is written compactly:

\[
\boxed{A\mathbf{x}=\mathbf{b}}
\]

### 1.1. Coefficient matrix and augmented matrix

Matrix A contains only the coefficients of the unknowns. The **augmented matrix** is formed by appending the constant column \(\mathbf b\) to the right of A:

\[
[A\mid\mathbf b]
\]

For example, the system:

\[
\begin{cases}
2x+y=5\\
x-y=1
\end{cases}
\]

has:

\[
A=\begin{bmatrix}2&1\\1&-1\end{bmatrix},
\qquad
\mathbf b=\begin{bmatrix}5\\1\end{bmatrix}
\]

and augmented matrix:

\[
[A\mid\mathbf b]
=
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right]
\]

The constant column is very important: two systems with the same coefficient matrix but different constant columns can have different solution structures.

### 1.2. Homogeneous and nonhomogeneous systems

A system of the form:

\[
A\mathbf x=\mathbf 0
\]

is called a **homogeneous system**. A system with \(\mathbf b\ne\mathbf0\) is called nonhomogeneous.

A homogeneous system always has at least the solution:

\[
\mathbf x=\mathbf0
\]

This solution is called the trivial solution. A nonhomogeneous system may have no solution, a unique solution, or infinitely many solutions.

## 2. Rank of a matrix

### 2.1. Intuitive definition

The rank of a matrix A, denoted \(\operatorname{rank}(A)\), is the maximum number of linearly independent rows or columns of A. Both ways of counting give the same result.

Rank measures the number of independent linear constraints that the rows of the matrix represent. Rows that are linear combinations of other rows do not increase the rank.

Example:

\[
A=
\begin{bmatrix}
1&2\\
2&4
\end{bmatrix}
\]

The second row equals twice the first row. There is only one linearly independent row, so:

\[
\operatorname{rank}(A)=1
\]

Conversely:

\[
B=
\begin{bmatrix}
1&2\\
3&1
\end{bmatrix}
\]

has two linearly independent rows, so \(\operatorname{rank}(B)=2\).

### 2.2. Rank via Gaussian elimination

We can use elementary row operations to bring a matrix to echelon form:

1. Swap two rows.
2. Multiply a row by a nonzero number.
3. Add a multiple of another row to a row.

These operations do not change the rank. In echelon form, the rank equals the number of pivots, which also equals the number of nonzero rows.

Example:

\[
\begin{bmatrix}
1&2&3\\
2&4&6\\
1&1&0
\end{bmatrix}
\xrightarrow{R_2-2R_1,\ R_3-R_1}
\begin{bmatrix}
1&2&3\\
0&0&0\\
0&-1&-3
\end{bmatrix}
\]

After arranging the nonzero rows above, there are two nonzero rows, so the rank equals 2.

### 2.3. Bounds on rank

For a matrix A with m rows and n columns:

\[
\boxed{0\leq\operatorname{rank}(A)\leq\min(m,n)}
\]

- Rank equals 0 when all elements equal 0.
- Rank equal to n means the columns are linearly independent; then A has a pivot in every column.
- If rank is less than n, at least one column lacks a pivot when solving the system in n unknowns.

Rank does not necessarily equal the number of rows or the number of columns. It counts the number of independent constraints, not the number of lines written down.

## 3. Rouché–Capelli theorem

The Rouché–Capelli theorem (also called the Kronecker–Capelli theorem) gives a necessary and sufficient condition for a linear system to have a solution.

For the system:

\[
A\mathbf x=\mathbf b
\]

where A has m rows and n columns:

\[
\boxed{
\text{The system has a solution}
\iff
\operatorname{rank}(A)
=
\operatorname{rank}([A\mid\mathbf b])
}
\]

In other words, adding the constant column to the coefficient matrix must not increase the rank if the system has a solution.

### 3.1. Why does this condition hold?

Each column of A is a vector in the space \(\mathbb R^m\). The equation \(A\mathbf x=\mathbf b\) says that the vector b must be a linear combination of the columns of A:

\[
\mathbf b=x_1\mathbf a_1+x_2\mathbf a_2+\cdots+x_n\mathbf a_n
\]

This happens if and only if adding b to the set of columns does not enlarge the column space. Equivalently, the rank of A equals the rank of the augmented matrix.

If b lies outside the space spanned by the columns of A, no choice of coefficients \(x_1,\ldots,x_n\) produces b; the system has no solution.

### 3.2. Complete classification

Let r be the rank of A and n be the number of unknowns:

| Condition | Conclusion |
|---|---|
| \(\operatorname{rank}(A)<\operatorname{rank}([A\mid\mathbf b])\) | No solution |
| \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])=n\) | Unique solution |
| \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])<n\) | Infinitely many solutions |

For systems with real coefficients, in the last case the solution set has at least one free parameter and contains infinitely many points.

### 3.3. Rule to remember

We can check in two steps:

1. Compare the two ranks to know whether the system has a solution.
2. If it has a solution, compare the common rank with the number of unknowns n to know whether the solution is unique or there are infinitely many solutions.

Do not conclude that a system has a unique solution merely because the number of equations equals the number of unknowns. The true condition is that the rank equals n and the system is consistent.

## 4. Using Gaussian elimination to determine the solution type

Gaussian elimination applies elementary row operations to the augmented matrix to bring the system into an easier-to-read form. These operations preserve the solution set:

- Swap two equations.
- Multiply both sides of an equation by the same nonzero number.
- Add a multiple of another equation to an equation.

After elimination, two key signs are:

- A row of the form \([0\ 0\ \cdots\ 0\mid c]\) with \(c\ne0\) represents the statement \(0=c\), so the system has no solution.
- If there is no contradictory row, the number of pivots indicates how many basic unknowns there are; columns without pivots correspond to free unknowns.

### 4.1. Unique solution case

Consider the system:

\[
\begin{cases}
2x+y=5\\
x-y=1
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right]
\]

Swap the two rows, then eliminate:

\[
\begin{aligned}
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right]
&\xrightarrow{R_1\leftrightarrow R_2}
\left[
\begin{array}{cc|c}
1&-1&1\\
2&1&5
\end{array}
\right]\\
&\xrightarrow{R_2-2R_1}
\left[
\begin{array}{cc|c}
1&-1&1\\
0&3&3
\end{array}
\right]\\
&\xrightarrow{R_2/3}
\left[
\begin{array}{cc|c}
1&-1&1\\
0&1&1
\end{array}
\right]\\
&\xrightarrow{R_1+R_2}
\left[
\begin{array}{cc|c}
1&0&2\\
0&1&1
\end{array}
\right]
\end{aligned}
\]

Both variable columns have pivots, and no contradictory row appears:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=2=n
\]

Therefore the system has a unique solution:

\[
\boxed{x=2,\qquad y=1}
\]

### 4.2. No-solution case

Consider the system:

\[
\begin{cases}
x+y=2\\
2x+2y=5
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{cc|c}
1&1&2\\
2&2&5
\end{array}
\right]
\xrightarrow{R_2-2R_1}
\left[
\begin{array}{cc|c}
1&1&2\\
0&0&1
\end{array}
\right]
\]

The last row corresponds to:

\[
0x+0y=1
\]

or \(0=1\), which is a contradiction. Therefore:

\[
\operatorname{rank}(A)=1,\qquad
\operatorname{rank}([A\mid\mathbf b])=2
\]

The two ranks differ, so the system has no solution.

We can see this directly: the second equation has a left-hand side twice that of the first equation, yet the right-hand side does not equal twice 2. Two lines have the same slope but different positions, so they do not intersect.

### 4.3. Infinitely many solutions case

Consider the system in three unknowns:

\[
\begin{cases}
x+y+z=4\\
x-y+z=2
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{ccc|c}
1&1&1&4\\
1&-1&1&2
\end{array}
\right]
\xrightarrow{R_2-R_1}
\left[
\begin{array}{ccc|c}
1&1&1&4\\
0&-2&0&-2
\end{array}
\right]
\]

Divide the second row by −2, then eliminate y from the first row:

\[
\left[
\begin{array}{ccc|c}
1&1&1&4\\
0&1&0&1
\end{array}
\right]
\xrightarrow{R_1-R_2}
\left[
\begin{array}{ccc|c}
1&0&1&3\\
0&1&0&1
\end{array}
\right]
\]

There are two pivots for three unknowns, with no contradictory row:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=2<3
\]

Unknown z has no pivot, so it is a free unknown. Set \(z=t\), we have:

\[
y=1,\qquad x+z=3
\]

Hence:

\[
\boxed{
(x,y,z)=(3-t,\ 1,\ t),\quad t\in\mathbb R
}
\]

Each real value of t gives a solution; since there are infinitely many values of t, the system has infinitely many solutions.

### 4.4. Comparison of the three examples

| Case | Rank A | Rank of augmented matrix | Unknowns | Conclusion |
|---|---:|---:|---:|---|
| 2-unknown system in 4.1 | 2 | 2 | 2 | Unique solution |
| 2-unknown system in 4.2 | 1 | 2 | 2 | No solution |
| 3-unknown system in 4.3 | 2 | 2 | 3 | Infinitely many solutions |

The deciding point is not merely the number of equations. We must compare the ranks of the two matrices, then compare the common rank with the number of unknowns.

## 5. Pivots, basic unknowns, and free unknowns

In echelon form, a **pivot** is the first nonzero element of a nonzero row. A column containing a pivot is called a pivot column.

- An unknown belonging to a pivot column is a basic unknown.
- An unknown belonging to a column without a pivot is a free unknown.

If a consistent system has n unknowns and rank r, the number of free unknowns is:

\[
\boxed{n-r}
\]

Each free unknown can be chosen arbitrarily in \(\mathbb R\); the basic unknowns are then determined by the remaining equations.

### 5.1. Writing solutions parametrically

From the example in section 4.3:

\[
\begin{cases}
x+z=3\\
y=1
\end{cases}
\]

Choosing \(z=t\), we get:

\[
\begin{bmatrix}
x\\y\\z
\end{bmatrix}
=
\begin{bmatrix}
3-t\\1\\t
\end{bmatrix}
=
\begin{bmatrix}
3\\1\\0
\end{bmatrix}
+t
\begin{bmatrix}
-1\\0\\1
\end{bmatrix}
,\quad t\in\mathbb R
\]

This representation shows that the solution set is a line in three-dimensional space: one particular solution plus all multiples of a direction vector.

### 5.2. Multiple free unknowns

If a consistent system has n unknowns and rank r, we can choose \(n-r\) independent parameters. For example, a system with 5 unknowns and rank 2 will have 3 free unknowns and a solution set depending on three parameters.

The smaller the rank compared to the number of unknowns, the larger the number of degrees of freedom, provided the system is consistent.

### 5.3. Number of solutions and degrees of freedom

For a linear system over \(\mathbb R\):

- No solution if the two ranks differ.
- Exactly one solution if the two ranks are equal and rank equals n.
- Infinitely many solutions if the two ranks are equal but less than n.

There is no case where a real linear system has exactly two or a finite number greater than one of solutions. When there are two distinct solutions, every affine combination on the line connecting them is also a solution, so there are infinitely many solutions.

## 6. Homogeneous systems and solution space

Consider the homogeneous system:

\[
A\mathbf x=\mathbf0
\]

The system always has the trivial solution \(\mathbf x=\mathbf0\), so it cannot have no solution.

By the rank theorem:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf0])
\]

Therefore:

- If \(\operatorname{rank}(A)=n\), the system has only the trivial solution.
- If \(\operatorname{rank}(A)<n\), the system has at least one free unknown and has infinitely many solutions, including nonzero solutions.

### 6.1. Solution space

The set of all solutions of a homogeneous system is:

\[
\operatorname{Null}(A)
=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}
\]

This is the **null space** of A, a subspace of \(\mathbb R^n\).

The rank–nullity theorem gives:

\[
\boxed{
\dim(\operatorname{Null}(A))
=n-\operatorname{rank}(A)
}
\]

The right-hand side is precisely the number of free unknowns in the homogeneous system.

### 6.2. Example of a homogeneous system with infinitely many solutions

Consider:

\[
\begin{cases}
x+2y-z=0\\
2x+4y-2z=0
\end{cases}
\]

The second equation is twice the first equation. The system has only one independent constraint:

\[
x+2y-z=0
\]

Choosing \(y=s\), \(z=t\), we get:

\[
x=-2s+t
\]

Thus:

\[
\boxed{
\mathbf x=
s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix},
\quad s,t\in\mathbb R
}
\]

The rank equals 1 and the number of unknowns equals 3, so the solution space has dimension \(3-1=2\).

## 7. Square systems and determinants

If A is an \(n\times n\) square matrix, the determinant gives a quick test for solutions.

### 7.1. Nonzero determinant

If:

\[
\det(A)\ne0
\]

then A is invertible and:

\[
\operatorname{rank}(A)=n
\]

For every vector b, the system:

\[
A\mathbf x=\mathbf b
\]

has the unique solution:

\[
\boxed{\mathbf x=A^{-1}\mathbf b}
\]

### 7.2. Zero determinant

If:

\[
\det(A)=0
\]

then A is singular and \(\operatorname{rank}(A)<n\). For a given vector b, there are two possibilities:

- If \(\operatorname{rank}(A)\ne\operatorname{rank}([A\mid\mathbf b])\), the system has no solution.
- If the two ranks are equal, the system has infinitely many solutions because rank is less than the number of unknowns n.

Therefore \(\det(A)=0\) does not by itself indicate that the system has no solution. The constant column must also be checked.

### 7.3. Example of a singular matrix

Consider:

\[
A=\begin{bmatrix}1&2\\2&4\end{bmatrix}
\]

We have:

\[
\det(A)=1\cdot4-2\cdot2=0
\]

With \(\mathbf b=(3,6)^T\), the system is:

\[
\begin{cases}
x+2y=3\\
2x+4y=6
\end{cases}
\]

The two equations are equivalent, so there are infinitely many solutions:

\[
(x,y)=(3-2t,t),\quad t\in\mathbb R
\]

If \(\mathbf b\) is replaced by \((3,7)^T\), we have:

\[
\begin{cases}
x+2y=3\\
2x+4y=7
\end{cases}
\]

The second equation contradicts twice the first equation; the system has no solution. Both systems use the same matrix A with zero determinant, yet the results differ due to different vectors b.

### 7.4. Do not use determinants for arbitrary rectangular matrices

The determinant is only defined for square matrices. For systems where the number of equations differs from the number of unknowns, or when classifying solutions in general, use the rank of A and the rank of the augmented matrix.

## 8. Geometric meaning of the solution cases

A linear equation in two unknowns usually represents a line in the plane. The solution of the system is the common intersection of the lines.

### 8.1. Unique solution: lines intersecting at one point

Two lines that are neither parallel nor coincident have exactly one intersection point. The coordinates of the intersection point are the unique solution of the system of two equations in two unknowns.

### 8.2. No solution: distinct parallel lines

Two lines with the same direction but different positions have no intersection point. The equations may have proportional coefficients while the constants are not in the same proportion; Gaussian elimination produces a contradictory row.

### 8.3. Infinitely many solutions: coincident lines

If two equations represent the same line, every point on that line satisfies both equations. One equation is a multiple of the other, so the system has one independent constraint for two unknowns.

### 8.4. In higher-dimensional spaces

With three unknowns, each linear equation represents a plane in three-dimensional space:

- Three planes may intersect at a single point.
- They may have no point in common.
- They may intersect along a line or coincide on a plane.

With more equations, the solution is the intersection of all hyperplanes. Matrix rank indicates the number of independent constraints; the number of free unknowns indicates the dimension of the solution set when the system is consistent.

## 9. Do the numbers of equations and unknowns predict the number of solutions?

Comparing m equations with n unknowns helps describe the system but is not enough to determine the solutions. Rank and consistency are the deciding factors.

### 9.1. Square system: m = n

A system with the same number of equations and unknowns:

- If \(\operatorname{rank}(A)=n\), the system has a unique solution.
- If \(\operatorname{rank}(A)<n\), the system has no solution or infinitely many solutions depending on the rank of the augmented matrix.

### 9.2. Overdetermined system: m > n

A system with more equations than unknowns is usually called an overdetermined system.

It can still have a unique solution if some equations are linear combinations of others and the system is consistent. Example:

\[
\begin{cases}
x+y=3\\
x-y=1\\
2x=4
\end{cases}
\]

The third equation is the sum of the first two equations. The system has the unique solution \(x=2,y=1\), despite having three equations and only two unknowns.

If the constraint equations contradict each other, the system has no solution.

### 9.3. Underdetermined system: m < n

A system with fewer equations than unknowns is called an underdetermined system.

Because:

\[
\operatorname{rank}(A)\leq m<n
\]

if the system is consistent then the common rank is less than the number of unknowns and the system has infinitely many solutions. If inconsistent, the system has no solution.

Therefore, an underdetermined system does not necessarily have a solution; however, once it has a solution, it cannot have a unique solution over \(\mathbb R\).

## 10. Applications and interpretation

### 10.1. Flow balancing

In a network, we can model flow conservation at nodes using a system of linear equations. If the system has no solution, the flow requirements or input data contradict each other. If there is a unique solution, the flow is completely determined. If there are infinitely many solutions, there are multiple ways to distribute flow satisfying the constraints.

### 10.2. Resource allocation

An allocation problem can use unknowns as the amount of resource assigned to each group and equations as total quantities or linear constraints. A unique solution gives a determined plan; infinitely many solutions indicate that additional criteria such as cost, fairness, or bounds are needed to choose one plan.

### 10.3. Data recovery

When data is missing or some relationships between values are known, a linear system can describe the remaining constraints. If the system has no solution, the data or assumptions contain a contradiction. If there are infinitely many solutions, the current information is insufficient to uniquely recover the data; more observations or constraints are needed.

### 10.4. Distinguishing infinitely many solutions from approximate solutions

An exact linear system \(A\mathbf x=\mathbf b\) may have no solution. In measurement applications, noisy data often prevents equations from being satisfied simultaneously with exact equality. In that case we can seek a least-squares solution to minimize the sum of squared residuals:

\[
\min_{\mathbf x}\|A\mathbf x-\mathbf b\|_2^2
\]

This is a different problem from classifying exact solutions. A least-squares solution can exist even when the original system has no solution.

## 11. Procedure for classifying and solving a system

When given a linear system, you can follow this sequence:

1. **Identify the number of unknowns.** Clearly record n and the order of variables.
2. **Form the matrices.** Write the coefficient matrix A, vector b, and augmented matrix \([A\mid b]\).
3. **Gaussian elimination.** Use elementary row operations to bring the augmented matrix to echelon form.
4. **Check for contradictory rows.** If there is a row with all coefficients equal to 0 but a nonzero right-hand side, the system has no solution.
5. **Count pivots.** The number of pivots in the coefficient matrix part gives the rank of A.
6. **Compare ranks.** If the system has no contradiction, rank A equals the rank of the augmented matrix.
7. **Compare with the number of unknowns.** If the number of pivots equals n, the solution is unique; if less than n, assign parameters to the free unknowns.
8. **Substitute to check.** Plug the solution or general solution back into the original system to verify.

### 11.1. Classification pseudocode

~~~text
classifyLinearSystem(A, b):
    M = rowReduce([A | b])

    rankA = numberOfPivotsInCoefficientPart(M)
    rankAug = numberOfNonzeroRowsInAugmentedMatrix(M)
    n = numberOfColumns(A)

    if rankA < rankAug:
        return "NO_SOLUTION"

    if rankA == n:
        return "UNIQUE_SOLUTION"

    return "INFINITELY_MANY_SOLUTIONS"
~~~

In the echelon form of the augmented matrix, if the system is consistent then every nonzero row has a pivot in the coefficient part. Thus the number of nonzero rows equals the rank of A and also equals the rank of the augmented matrix. If a row \([0\ \cdots\ 0\mid c]\), \(c\ne0\), appears, that row increases the rank of the augmented matrix without increasing the rank of A.

The pseudocode only describes the algebraic principle. When implementing with floating-point real numbers, pivot identification needs a tolerance threshold and numerically stable techniques; comparing a very small number to 0 using exact comparison can lead to false conclusions.

## 12. Common mistakes

**Comparing only the number of equations with the number of unknowns.** A square system can still have no solution or infinitely many solutions. Rank must be checked.

**Computing only the rank of A.** The rank of A alone is not enough to know whether the system has a solution. It must be compared with the rank of the augmented matrix.

**Concluding \(\det(A)=0\) means no solution.** A zero determinant only indicates that the square matrix is singular. The system may have no solution or infinitely many solutions depending on vector b.

**Confusing a 0 row with a contradictory row.** A row \([0\ \cdots\ 0\mid0]\) is the true equation \(0=0\), causing no contradiction. Only a row \([0\ \cdots\ 0\mid c]\), \(c\ne0\), makes the system have no solution.

**Counting pivots of the entire augmented matrix to deduce the number of basic unknowns.** A pivot in the constant column signals a contradictory row; the number of basic unknowns must count pivots in the coefficient part A.

**Assuming an unknown without a pivot equals 0.** A free unknown is set to an arbitrary parameter, not 0 by default. Setting it to 0 only produces a single particular solution if the system is consistent.

**Forgetting to express the full solution.** When there are infinitely many solutions, all free parameters and expressions for basic unknowns must be indicated.

**Saying a homogeneous system can have no solution.** The system \(A\mathbf x=\mathbf0\) always has the trivial solution \(\mathbf x=\mathbf0\).

**Assuming an underdetermined system always has a solution.** A system with fewer equations than unknowns can still be contradictory. If consistent, it has infinitely many solutions.

**Assuming an overdetermined system always has no solution.** Some equations can be linearly dependent on other equations. A system with more equations than unknowns can still have a unique solution.

**Confusing an exact solution with a least-squares solution.** A least-squares solution reduces the residual, but does not necessarily satisfy every equation exactly.

**Not re-checking the solution.** Substituting the solution into the original system helps detect sign errors, operation errors, or parameterization mistakes.

## 13. Self-check exercises

### Exercise 1: Write the augmented matrix

Write the augmented matrix of the system:

\[
\begin{cases}
3x-2y=7\\
x+4y=5
\end{cases}
\]

**Answer:**

\[
\left[
\begin{array}{cc|c}
3&-2&7\\
1&4&5
\end{array}
\right]
\]

### Exercise 2: Determine rank

Find the rank of:

\[
A=\begin{bmatrix}1&2\\2&4\end{bmatrix}
\]

**Answer:** The second row equals twice the first row, so there is only one independent row. Hence \(\operatorname{rank}(A)=1\).

### Exercise 3: Recognize no solution

How many solutions does the system:

\[
\begin{cases}
x+y=1\\
2x+2y=3
\end{cases}
\]

have?

**Answer:** Multiplying the first equation by 2 gives \(2x+2y=2\), contradicting the second equation. The system has no solution; rank A equals 1, and rank of the augmented matrix equals 2.

### Exercise 4: Unique solution

Solve the system:

\[
\begin{cases}
x+y=5\\
x-y=1
\end{cases}
\]

**Answer:** Adding the two equations gives \(2x=6\), so \(x=3\). Substituting into the first equation gives \(y=2\). The system has the unique solution \((3,2)\).

### Exercise 5: Infinitely many solutions

Classify the system:

\[
\begin{cases}
x+2y=4\\
2x+4y=8
\end{cases}
\]

**Answer:** The two equations are equivalent. Both rank A and rank of the augmented matrix equal 1, less than 2 unknowns. The system has infinitely many solutions:

\[
(x,y)=(4-2t,t),\quad t\in\mathbb R
\]

### Exercise 6: Apply Rouché–Capelli

A system has 4 unknowns, \(\operatorname{rank}(A)=3\), and \(\operatorname{rank}([A\mid b])=3\). What type of solution does the system have?

**Answer:** The system is consistent because the two ranks are equal. Since rank 3 is less than 4 unknowns, the system has infinitely many solutions and one free unknown.

### Exercise 7: Classify by rank

A system has 3 unknowns, rank A equals 2, and rank of the augmented matrix equals 3. Conclusion?

**Answer:** The two ranks differ, so the system has no solution.

### Exercise 8: Homogeneous system

A homogeneous system has 5 unknowns and coefficient matrix rank equal to 5. How many solutions does the system have?

**Answer:** It has only the trivial solution \(\mathbf x=\mathbf0\), because rank equals the number of unknowns.

### Exercise 9: Solution space

A homogeneous system has 6 unknowns and rank 4. What is the dimension of the solution space?

**Answer:**

\[
\dim(\operatorname{Null}(A))=6-4=2
\]

### Exercise 10: Determinant

A square matrix A has \(\det(A)\ne0\). How many solutions does \(A\mathbf x=\mathbf b\) have for each b?

**Answer:** It has exactly one solution for every vector b, because A is invertible.

### Exercise 11: Zero determinant

A square matrix A has \(\det(A)=0\). Can we conclude that the system \(A\mathbf x=\mathbf b\) has no solution?

**Answer:** No. The system may have no solution if the two ranks differ, or infinitely many solutions if the two ranks are equal. Since rank A is less than n, the system cannot have a unique solution.

### Exercise 12: Underdetermined system

A system has 2 equations and 5 unknowns. If the system is consistent, what is the minimum number of free unknowns?

**Answer:** The rank cannot exceed 2, so the number of free unknowns \(5-r\geq3\). The system has at least three free parameters.

### Exercise 13: Overdetermined system

A system has 5 equations, 3 unknowns, and rank A equal to 3. If the rank of the augmented matrix also equals 3, how many solutions does the system have?

**Answer:** The system is consistent and rank equals the number of unknowns, so it has a unique solution.

### Exercise 14: Distinguish a 0 row

In the following augmented matrix, does the system have no solution?

\[
\left[
\begin{array}{cc|c}
1&2&3\\
0&0&0
\end{array}
\right]
\]

**Answer:** No. The last row represents \(0=0\), not a contradiction. The system has one pivot for two unknowns, so it has infinitely many solutions.

## Conclusion

For a linear system \(A\mathbf x=\mathbf b\), the condition for having a solution is \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])\). If the two ranks differ, the system has no solution. If they are equal and equal to the number of unknowns n, the system has a unique solution; if they are equal but less than n, the system has infinitely many solutions with \(n-r\) free unknowns. Gaussian elimination finds the rank, detects contradictory rows, and expresses solutions parametrically. For square systems, a nonzero determinant guarantees a unique solution for every constant vector; a zero determinant requires additionally checking consistency. Always distinguish exact solutions from approximate solutions and interpret results according to the constraints of the problem.
